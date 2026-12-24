"""Ciò che i controlli hanno in comune: che cosa è cambiato, com'era prima e come si confrontano gli errori."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tarfile
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path, PurePosixPath
from typing import TypeVar

from gate_checks.changes import Change, deleted, since

MIN_COVERAGE = 70
_Json = TypeVar("_Json", list, dict)
_SECRET_VARIABLE = re.compile(r"API_KEY|SECRET|TOKEN|PASSWORD|CREDENTIALS|^AWS_|^AZURE_|DATABASE_URL", re.IGNORECASE)


class GateError(RuntimeError):
    """Un controllo non è riuscito a partire o a finire: il gate è rosso."""


@dataclass(frozen=True, slots=True)
class Finding:
    """Qualcosa da correggere."""

    rule: str
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        place = f"{self.path}:{self.line}" if self.line else self.path
        return f"{place} [{self.rule}] {self.message}" if place else f"[{self.rule}] {self.message}"


@dataclass
class Gate:
    """Lo stato condiviso dai controlli: che cosa è cambiato e com'era prima."""

    root: Path
    start: str
    scratch: Path
    log: list[str] = field(default_factory=list)

    @cached_property
    def changes(self) -> list[Change]:
        return since(self.root, self.start)

    @cached_property
    def deleted(self) -> list[str]:
        return deleted(self.root, self.start)

    @cached_property
    def python(self) -> list[Change]:
        """I file Python da controllare: i test restano fuori, come in `make lint`."""
        return [c for c in self.changes if c.path.endswith(".py") and not c.path.startswith("tests/")]

    @cached_property
    def before(self) -> Path:
        """Una copia del codice com'era nel commit di partenza."""
        target = self.scratch / "before"
        target.mkdir()
        archive = subprocess.run(["git", "archive", self.start], cwd=self.root, capture_output=True, check=False)
        if archive.returncode != 0:
            raise GateError(archive.stderr.decode(errors="replace"))
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            tar.extractall(target, filter="data")
        return target

    def run(
        self, command: Sequence[str], cwd: Path, env: Mapping[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        done = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
        )
        self.log.append(f"$ {' '.join(command)}\n[uscita {done.returncode}]\n{done.stdout}{done.stderr}")
        return done

    def python_tool(self, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        # -I: un file del progetto, per esempio ruff.py, non può prendere il posto dello strumento
        return self.run([sys.executable, "-I", "-m", *args], cwd)


def relative(path: str, tree: Path) -> str:
    absolute = Path(path)
    return absolute.relative_to(tree).as_posix() if absolute.is_absolute() else PurePosixPath(path).as_posix()


def parse_json(done: subprocess.CompletedProcess[str], tool: str, expected: type[_Json]) -> _Json:
    try:
        result = json.loads(done.stdout)
    except json.JSONDecodeError:
        result = None
    if not isinstance(result, expected):
        raise GateError(f"{tool} non ha dato un risultato leggibile: {done.stderr.strip()[-500:]}")
    return result


def only_new(changes: Sequence[Change], now: Sequence[Finding], before: Sequence[Finding]) -> list[Finding]:
    """Gli errori delle coppie (file, regola) che ne hanno più di prima."""
    by_path = {change.path: change for change in changes}
    allowed = Counter((finding.path, finding.rule) for finding in before)
    current: dict[tuple[str, str], list[Finding]] = {}
    for finding in now:
        current.setdefault((finding.path, finding.rule), []).append(finding)

    result: list[Finding] = []
    for (path, rule), findings in current.items():
        change = by_path.get(path)
        old_path = change.old_path if change else path
        limit = allowed[(old_path, rule)] if old_path else 0
        if len(findings) <= limit:
            continue
        added = change.added if change else frozenset[int]()
        on_new_lines = [finding for finding in findings if finding.line in added]
        result.extend(on_new_lines if len(on_new_lines) >= len(findings) - limit else findings)
    return result


def compare(
    changes: Sequence[Change],
    check: Callable[[Path, list[str]], list[Finding]],
    now_tree: Path,
    before_tree: Callable[[], Path],
) -> list[Finding]:
    """Esegue `check` sui file modificati e, se trova qualcosa, sugli stessi file com'erano prima."""
    now = check(now_tree, [change.path for change in changes]) if changes else []
    old_paths = [change.old_path for change in changes if change.old_path]
    before = check(before_tree(), old_paths) if now and old_paths else []
    return only_new(changes, now, before)


def last_line(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1].strip() if lines else "nessun messaggio"


def clean_environment() -> dict[str, str]:
    """L'ambiente senza chiavi: un test non deve poter chiamare un'API a pagamento."""
    kept = {name: value for name, value in os.environ.items() if not _SECRET_VARIABLE.search(name)}
    if sys.version_info >= (3, 12):
        kept["COVERAGE_CORE"] = "sysmon"  # quasi quattro volte più veloce
    # In modalità DEV LiteLLM rilegge il file .env e le chiavi tornerebbero
    return {**kept, "TZ": "UTC", "LITELLM_LOCAL_MODEL_COST_MAP": "True", "LITELLM_MODE": "PRODUCTION"}


def low_coverage(
    root: Path, measured: Sequence[Change], lines: Mapping[str, tuple[set[int], set[int]]]
) -> list[Finding]:
    """Le righe nuove mai eseguite, se quelle eseguite sono meno del minimo. `lines`: eseguite e non, per file."""
    covered, missing = 0, {}
    for change in measured:
        executed, not_executed = lines.get(change.path) or (set(), _code_lines(root / change.path))
        covered += len(change.added & executed)
        missing[change.path] = sorted(change.added & not_executed)
    total = covered + sum(map(len, missing.values()))
    if not total or covered * 100 >= total * MIN_COVERAGE:
        return []
    percentage = covered * 100 // total
    return [
        Finding(f"copertura {percentage}%, minimo {MIN_COVERAGE}%", path, rows[0], f"mai eseguite: {_ranges(rows)}")
        for path, rows in missing.items()
        if rows
    ]


def _code_lines(path: Path) -> set[int]:
    """Le righe di un file mai caricato dai test: si contano tutte, tranne quelle vuote e i commenti."""
    rows = path.read_text(encoding="utf-8").splitlines()
    return {number for number, row in enumerate(rows, 1) if row.strip() and not row.strip().startswith(("#", "//"))}


def _ranges(rows: Sequence[int]) -> str:
    groups: list[list[int]] = []
    for row in rows:
        if groups and row == groups[-1][-1] + 1:
            groups[-1].append(row)
        else:
            groups.append([row])
    return ", ".join(str(group[0]) if len(group) == 1 else f"{group[0]}-{group[-1]}" for group in groups)
