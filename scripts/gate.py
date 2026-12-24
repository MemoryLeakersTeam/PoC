"""Il gate: un comando che esegue tutti i controlli e risponde sì o no.

    python scripts/gate.py [--base origin/develop]

Se è verde stampa una riga. Se è rosso dice regola, file e riga; l'uscita completa è in `.gate.log`.
Lint, formato e tipi bloccano solo gli errori nuovi: per ogni file modificato, quelli di ciascuna
regola non possono superare quelli del commit da cui parte il ramo.
"""

from __future__ import annotations

import argparse
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from gate_checks import dashboard, python
from gate_checks.changes import GitError, git
from gate_checks.common import Finding, Gate, GateError
from secret_scan import find_secrets

LOG = ".gate.log"
MAX_SHOWN = 20


def check_secrets(gate: Gate) -> list[Finding]:
    advice = "togli la chiave; se non lo è, aggiungi «pragma: allowlist secret» in un commento sulla riga"
    return [Finding(kind, path, line, advice) for path, line, kind in find_secrets(gate.root, gate.changes)]


CHECKS: tuple[tuple[str, Callable[[Gate], list[Finding]]], ...] = (
    ("chiavi", check_secrets),
    ("formato", python.check_format),
    ("lint", python.check_lint),
    ("tipi", python.check_types),
    ("import", python.check_imports),
    ("test e copertura", python.check_tests),
    ("dashboard: formato", dashboard.check_format),
    ("dashboard: lint", dashboard.check_lint),
    ("dashboard: tipi", dashboard.check_types),
    ("dashboard: test e copertura", dashboard.check_tests),
    ("dashboard: compilazione", dashboard.check_build),
)


def run_checks(gate: Gate) -> dict[str, list[Finding]]:
    failed: dict[str, list[Finding]] = {}
    for name, check in CHECKS:
        gate.log.append(f"\n===== {name} =====")
        try:
            findings = check(gate)
        except (GateError, GitError, OSError) as error:
            findings = [Finding("controllo non riuscito", "", 0, str(error))]
        if findings:
            failed[name] = findings
            gate.log.extend(str(finding) for finding in findings)
    return failed


def report(failed: Mapping[str, Sequence[Finding]]) -> str:
    lines = [f"❌ Gate rosso: {', '.join(failed)}"]
    for name, findings in failed.items():
        lines.append(f"\n{name}:")
        lines.extend(f"  {finding}" for finding in findings[:MAX_SHOWN])
        if len(findings) > MAX_SHOWN:
            lines.append(f"  … e altri {len(findings) - MAX_SHOWN}")
    lines.append(f"\nUscita completa in {LOG}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Esegue tutti i controlli del PoC.")
    parser.add_argument("--base", default="origin/develop", help="ramo con cui confrontarsi")
    base = parser.parse_args(argv).base
    began = time.monotonic()
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip()).resolve()
        start = git(root, "merge-base", base, "HEAD").strip()
    except GitError as error:
        print(f"❌ Gate rosso: non trovo il punto di partenza da {base} ({error}). Prova «git fetch origin».")
        return 1

    with tempfile.TemporaryDirectory(prefix="gate-") as scratch:
        gate = Gate(root, start, Path(scratch).resolve())
        failed = run_checks(gate)
    (root / LOG).write_text("\n".join(gate.log), encoding="utf-8")
    if failed:
        print(report(failed))
        return 1
    seconds = round(time.monotonic() - began)
    print(f"✅ Gate verde: {len(CHECKS)} controlli rispetto a {base} ({start[:10]}) in {seconds} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
