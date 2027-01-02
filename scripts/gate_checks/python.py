"""I controlli sul codice Python."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from approval_check import is_gate_file

from gate_checks.common import (
    Finding,
    Gate,
    clean_environment,
    compare,
    last_line,
    low_coverage,
    parse_json,
    relative,
)

CACHE_TESTS = "tests/test_litellm/caching"
TEAM_TESTS = "tests/memoryleakers"
GATE_TESTS = ("tests/gate", "tests/test_litellm/test_git_hooks.py")
PRODUCT_DIRS = ("litellm/", "memoryleakers/cache/")
# Test instabili di LiteLLM esclusi dal blocco (procedura leggera, PR #218).
FLAKY_TESTS = (
    "tests/test_litellm/caching/test_s3_cache.py::test_s3_cache_async_set_cache_pipeline",
    "tests/test_litellm/caching/test_s3_cache.py::test_s3_cache_concurrent_async_operations",
)
CIRCULAR_IMPORTS = "tests/documentation_tests/test_circular_imports.py"
_FAILED_TEST = re.compile(r"^(?:FAILED|ERROR) ([^\s:]+)(?:::(.+?))?(?: - (.*))?$", re.MULTILINE)


def check_lint(gate: Gate) -> list[Finding]:
    def lint(tree: Path, paths: list[str]) -> list[Finding]:
        found: dict[tuple[str, int, int, str], Finding] = {}
        configs = (
            ("ruff.toml", paths),
            ("ruff-strict.toml", [path for path in paths if path.startswith(PRODUCT_DIRS)]),
        )
        for config, targets in configs:
            if not targets:
                continue
            options = ["--no-cache", "--force-exclude", "--exit-zero", "--output-format=json"]
            done = gate.python_tool("ruff", "check", *options, f"--config={gate.root / config}", *targets, cwd=tree)
            for item in parse_json(done, "ruff", list):
                rule, path = item["code"] or "sintassi", relative(item["filename"], tree)
                row, column = item["location"]["row"], item["location"]["column"]
                found[(path, row, column, rule)] = Finding(rule, path, row, item["message"])
        return list(found.values())

    return compare(gate.python, lint, gate.root, lambda: gate.before)


def check_format(gate: Gate) -> list[Finding]:
    def unformatted(tree: Path, paths: list[str]) -> list[Finding]:
        options = ["--check", "--no-cache", "--force-exclude", f"--config={gate.root / 'ruff.toml'}"]
        done = gate.python_tool("ruff", "format", *options, *paths, cwd=tree)
        found = re.findall(r"^Would reformat: (.+)$", done.stdout, re.MULTILINE)
        return [Finding("formato", relative(path, tree), 0, "esegui «ruff format» su questo file") for path in found]

    return compare(gate.python, unformatted, gate.root, lambda: gate.before)


def check_types(gate: Gate) -> list[Finding]:
    settings = json.loads((gate.root / "pyrightconfig.json").read_text(encoding="utf-8"))
    skipped = tuple(settings.pop("exclude", []))

    def types(tree: Path, paths: list[str]) -> list[Finding]:
        wanted = [str(tree / path) for path in paths if path.startswith(PRODUCT_DIRS) and path not in skipped]
        if not wanted:
            return []
        config = gate.scratch / "pyright.json"
        config.write_text(json.dumps({**settings, "include": wanted, "extraPaths": [str(tree)]}), encoding="utf-8")
        options = ["--outputjson", f"--pythonpath={sys.executable}", f"--project={config}"]
        result = parse_json(gate.python_tool("basedpyright", *options, cwd=tree), "basedpyright", dict)
        return [
            Finding(
                item.get("rule", "sintassi"),
                relative(item["file"], tree),
                item["range"]["start"]["line"] + 1,
                item["message"].splitlines()[0],
            )
            for item in result["generalDiagnostics"]
            if item["severity"] == "error"
        ]

    return compare(gate.python, types, gate.root, lambda: gate.before)


def check_imports(gate: Gate) -> list[Finding]:
    circular = gate.run([sys.executable, str(gate.root / CIRCULAR_IMPORTS)], gate.root / "litellm")
    everything = gate.run([sys.executable, "-c", "from litellm import *"], gate.root, clean_environment())
    return [
        Finding("import", "", 0, last_line(done.stdout + done.stderr))
        for done in (circular, everything)
        if done.returncode != 0
    ]


def _tests_to_run(gate: Gate) -> list[str]:
    changed = [c.path for c in gate.changes if re.fullmatch(r"tests/(?:.+/)?test_[^/]+\.py", c.path)]
    always = [CACHE_TESTS]
    if (gate.root / TEAM_TESTS).exists():
        always.append(TEAM_TESTS)
    if any(is_gate_file(path) for path in (*gate.deleted, *(change.path for change in gate.changes))):
        always += [path for path in GATE_TESTS if (gate.root / path).exists()]
    folders = tuple(f"{path}/" for path in always)
    return [*always, *(path for path in changed if path not in always and not path.startswith(folders))]


def check_tests(gate: Gate) -> list[Finding]:
    """Esegue i test e misura la copertura delle righe nuove."""
    measured = [c for c in gate.python if c.path.startswith((*PRODUCT_DIRS, "scripts/")) and c.added]
    settings = gate.scratch / "coverage.ini"
    include = "".join(f"\n    {change.path}" for change in measured)
    data_file = gate.scratch / "coverage.data"
    settings.write_text(
        f"[run]\nrelative_files = true\ndata_file = {data_file}\ninclude ={include}\n", encoding="utf-8"
    )
    runner = ["coverage", "run", f"--rcfile={settings}", "-m", "pytest"] if measured else ["pytest"]
    deselect = [f"--deselect={test}" for test in FLAKY_TESTS]
    options = ["-q", "-rfE", "--tb=short", "-p", "no:cacheprovider", "-p", "no:xdist", *deselect]
    command = [sys.executable, "-m", *runner, *options, *_tests_to_run(gate)]
    done = gate.run(command, gate.root, clean_environment())
    if done.returncode != 0:
        failed = [
            Finding("test", path, 0, " ".join(part for part in (name, message) if part))
            for path, name, message in _FAILED_TEST.findall(done.stdout)
        ]
        return failed or [Finding("test", "", 0, last_line(done.stdout + done.stderr))]
    if not measured:
        return []
    output = gate.scratch / "coverage.json"
    gate.python_tool("coverage", "json", f"--rcfile={settings}", f"-o{output}", cwd=gate.root)
    files = json.loads(output.read_text(encoding="utf-8"))["files"] if output.exists() else {}
    lines = {path: (set(data["executed_lines"]), set(data["missing_lines"])) for path, data in files.items()}
    return low_coverage(gate.root, measured, lines)
