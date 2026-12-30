"""I controlli sulla dashboard in TypeScript. Partono solo se una modifica tocca `ui/litellm-dashboard`."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from gate_checks.changes import Change
from gate_checks.common import (
    Finding,
    Gate,
    GateError,
    clean_environment,
    compare,
    last_line,
    low_coverage,
    only_new,
    parse_json,
    relative,
)

UI = "ui/litellm-dashboard"
# Prima e dopo si controllano con le stesse regole, quelle attuali.
CONFIGS = ("eslint.config.mjs", "tsconfig.json", ".prettierrc", ".prettierignore", "next-env.d.ts", "package.json")
_CODE = re.compile(r"\.(?:ts|tsx|js|jsx|mjs|cjs)$")
_TEST = re.compile(r"\.(?:test|spec)\.tsx?$")
_TYPE_ERROR = re.compile(r"^(.+?)\((\d+),\d+\): error (TS\d+): (.*)$", re.MULTILINE)
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def changes(gate: Gate) -> list[Change]:
    """Le modifiche alla dashboard, con i percorsi relativi alla sua cartella. I documenti non contano."""

    def inside(path: str | None) -> str | None:
        return path.removeprefix(f"{UI}/") if path and path.startswith(f"{UI}/") else None

    return [
        replace(change, path=change.path.removeprefix(f"{UI}/"), old_path=inside(change.old_path))
        for change in gate.changes
        if change.path.startswith(f"{UI}/") and not change.path.endswith(".md")
    ]


def _touched(gate: Gate) -> bool:
    """Anche un file cancellato può rompere il resto della dashboard."""
    return bool(changes(gate)) or any(path.startswith(f"{UI}/") and not path.endswith(".md") for path in gate.deleted)


def _code(gate: Gate) -> list[Change]:
    return [change for change in changes(gate) if _CODE.search(change.path)]


def _environment() -> dict[str, str]:
    return {**clean_environment(), "NEXT_TELEMETRY_DISABLED": "1", "NO_COLOR": "1"}


def _run(gate: Gate, tree: Path, tool: str, *args: str) -> subprocess.CompletedProcess[str]:
    modules = gate.root / UI / "node_modules"
    if not modules.is_dir():
        raise GateError(f"mancano le dipendenze della dashboard: esegui «npm ci» in {UI}")
    return gate.run([str(modules / ".bin" / tool), *args], tree, _environment())


def _before(gate: Gate) -> Path:
    """La dashboard com'era prima, con le dipendenze e le regole attuali."""
    tree = gate.before / UI
    modules = tree / "node_modules"
    if tree.is_dir() and not modules.exists():
        modules.symlink_to(gate.root / UI / "node_modules", target_is_directory=True)
        (tree / "eslint-suppressions.json").unlink(missing_ok=True)
        for config in CONFIGS:
            if (gate.root / UI / config).exists():
                shutil.copy(gate.root / UI / config, tree / config)
    return tree


def _in_repository(findings: Sequence[Finding]) -> list[Finding]:
    return [replace(finding, path=f"{UI}/{finding.path}") for finding in findings]


def check_format(gate: Gate) -> list[Finding]:
    def unformatted(tree: Path, paths: list[str]) -> list[Finding]:
        done = _run(gate, tree, "prettier", "--list-different", "--ignore-unknown", *paths)
        if done.returncode not in (0, 1):
            raise GateError(f"prettier: {last_line(done.stderr)}")
        return [Finding("formato", path, 0, "esegui «npx prettier --write»") for path in done.stdout.splitlines()]

    return _in_repository(compare(changes(gate), unformatted, gate.root / UI, lambda: _before(gate)))


def check_lint(gate: Gate) -> list[Finding]:
    def lint(tree: Path, paths: list[str]) -> list[Finding]:
        done = _run(gate, tree, "eslint", "--format=json", "--no-warn-ignored", *paths)
        return [
            Finding(item["ruleId"] or "eslint", relative(file["filePath"], tree), item.get("line", 0), message)
            for file in parse_json(done, "eslint", list)
            for item in file["messages"]
            for message in [item["message"].splitlines()[0]]
        ]

    return _in_repository(compare(_code(gate), lint, gate.root / UI, lambda: _before(gate)))


def check_types(gate: Gate) -> list[Finding]:
    """TypeScript legge sempre tutto il progetto: si vede anche un errore causato in un file non modificato."""
    if not _touched(gate):
        return []

    def types(tree: Path) -> list[Finding]:
        done = _run(gate, tree, "tsc", "--noEmit", "--incremental", "false", "--pretty", "false", "--project", ".")
        found = [Finding(rule, path, int(line), text) for path, line, rule, text in _TYPE_ERROR.findall(done.stdout)]
        if done.returncode != 0 and not found:
            raise GateError(f"tsc: {last_line(done.stdout + done.stderr)}")
        # In .next ci sono i resti dell'ultima compilazione: quella nuova la controlla check_build
        return [finding for finding in found if not finding.path.startswith(".next/")]

    now = types(gate.root / UI)
    tree = _before(gate) if now else None
    return _in_repository(only_new(changes(gate), now, types(tree) if tree and tree.is_dir() else []))


def _measured(change: Change) -> bool:
    is_source = change.path.startswith("src/") and change.path.endswith((".ts", ".tsx"))
    return is_source and bool(change.added) and not _TEST.search(change.path) and not change.path.endswith(".d.ts")


def _literal(path: str) -> str:
    """Le cartelle di Next.js hanno parentesi nel nome, che in un filtro avrebbero un altro significato."""
    return re.sub(r"([()\[\]{}*?!])", r"\\\1", path)


def check_tests(gate: Gate) -> list[Finding]:
    """I test collegati ai file modificati e la copertura delle righe nuove."""
    related = [change for change in _code(gate) if change.path.startswith(("src/", "tests/"))]
    if not related:
        return []
    measured = [change for change in related if _measured(change)]
    reports = gate.scratch / "copertura-dashboard"
    options = ["--run", "--passWithNoTests", "--reporter=dot"]
    if measured:
        options += ["--coverage.enabled", "--coverage.reporter=lcovonly", f"--coverage.reportsDirectory={reports}"]
        options += [f"--coverage.include={_literal(change.path)}" for change in measured]
    done = _run(gate, gate.root / UI, "vitest", "related", *(change.path for change in related), *options)
    if done.returncode != 0:
        output = _ANSI.sub("", done.stdout + done.stderr)
        failed = dict.fromkeys(re.findall(r"^\s*FAIL\s+(\S+)(?:\s+>\s+(.+))?$", output, re.MULTILINE))
        findings = [Finding("test", path, 0, name or "il file non parte") for path, name in failed]
        return _in_repository(findings) or [Finding("test", UI, 0, last_line(output))]
    report = reports / "lcov.info"
    lines = _read_lcov(report.read_text(encoding="utf-8"), gate.root / UI) if report.exists() else {}
    return _in_repository(low_coverage(gate.root / UI, measured, lines))


def _read_lcov(text: str, tree: Path) -> dict[str, tuple[set[int], set[int]]]:
    lines: dict[str, tuple[set[int], set[int]]] = {}
    current: tuple[set[int], set[int]] = (set(), set())
    for row in text.splitlines():
        if row.startswith("SF:"):
            current = lines.setdefault(relative(row[3:].replace(os.sep, "/"), tree), (set(), set()))
        elif row.startswith("DA:"):
            number, hits = row[3:].split(",")[:2]
            current[0 if int(hits) else 1].add(int(number))
    return lines


def check_build(gate: Gate) -> list[Finding]:
    if not _touched(gate):
        return []
    npm = shutil.which("npm")
    if npm is None:
        raise GateError("manca npm: installa Node.js")
    done = gate.run([npm, "run", "build"], gate.root / UI, _environment())
    if done.returncode == 0:
        return []
    output = _ANSI.sub("", done.stdout + done.stderr)
    errors = [line.strip() for line in output.splitlines() if re.search(r"error", line, re.IGNORECASE)]
    return [Finding("compilazione", UI, 0, " · ".join(errors[:3]) or last_line(output))]
