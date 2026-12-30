"""Cerca chiavi e password nelle righe nuove, senza mai stamparle e senza contattare nessuno.

Lanciato da solo controlla ciò che sta per entrare nel commit: lo usa l'hook `.githooks/pre-commit`.
"""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path

from detect_secrets.core import scan
from detect_secrets.settings import default_settings
from gate_checks.changes import Change, git, staged

# Segnala ogni «password: …» e «api_key: …», quindi soprattutto segnaposto: un allarme quasi sempre falso si ignora.
# Restano i riconoscitori di chiavi vere: AWS, OpenAI, GitHub, chiavi private, credenziali negli URL, testo casuale.
TOO_NOISY = "KeywordDetector"


def find_secrets(root: Path, changes: Sequence[Change]) -> list[tuple[str, int, str]]:
    """Terne (file, riga, tipo di chiave) per le righe nuove dei file sotto `root`."""
    found: set[tuple[str, int, str]] = set()
    with default_settings() as settings:  # non verifica le chiavi in rete e rispetta «pragma: allowlist secret»
        settings.disable_plugins(TOO_NOISY)
        for change in changes:
            secrets = [(secret.line_number, secret.type) for secret in scan.scan_file(str(root / change.path))]
            secrets += _scan_raw_lines(root, change)
            found.update((change.path, line, kind) for line, kind in secrets if line in change.added)
    return sorted(found)


def _scan_raw_lines(root: Path, change: Change) -> list[tuple[int, str]]:
    """Rilegge le righe nuove come testo semplice.

    Dei file YAML e INI la libreria guarda solo i valori e salta i commenti. La prima riga non è valida
    in nessuno dei due formati, quindi la copia viene letta così com'è; il nome resta lo stesso perché
    la libreria esclude da sola alcuni file, come quelli che fissano le versioni delle dipendenze.
    """
    try:
        rows = (root / change.path).read_text(encoding="utf-8").split("\n")
    except (UnicodeDecodeError, OSError):
        return []
    kept = [row if number in change.added or "allowlist" in row else "" for number, row in enumerate(rows, 1)]
    with tempfile.TemporaryDirectory(prefix="chiavi-") as folder:
        copy = Path(folder) / Path(change.path).name
        copy.write_text("\n".join(["@{[", *kept]), encoding="utf-8")
        return [(secret.line_number - 1, secret.type) for secret in scan.scan_file(str(copy))]


def _export_index(root: Path, changes: Sequence[Change], target: Path) -> None:
    """Copia i file come sono nel prossimo commit, che può essere diverso dal disco."""
    paths = [change.path for change in changes]
    if paths:
        git(root, "checkout-index", f"--prefix={target}/", "--", *paths)


def main() -> int:
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    changes = staged(root)
    with tempfile.TemporaryDirectory(prefix="chiavi-") as folder:
        _export_index(root, changes, Path(folder))
        found = find_secrets(Path(folder), changes)
    if not found:
        return 0
    print("❌ Commit fermato: il repository è pubblico e queste righe sembrano contenere una chiave.")
    for path, line, kind in found:
        print(f"  {path}:{line} [{kind}]")
    print("Toglila dal file. Se non è una chiave, aggiungi «pragma: allowlist secret» in un commento sulla riga.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
