"""Che cosa è cambiato rispetto a un commit di partenza. Usato dal gate e dalla ricerca di chiavi."""

from __future__ import annotations

import ast
import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


class GitError(RuntimeError):
    """Un comando di Git non è riuscito."""


@dataclass(frozen=True, slots=True)
class Change:
    """Un file aggiunto o modificato."""

    path: str
    old_path: str | None
    """Il percorso nel commit di partenza; `None` se il file è nuovo."""
    added: frozenset[int]
    """I numeri delle righe nuove."""


def git(root: Path, *args: str) -> str:
    command = ["git", "-c", "core.quotePath=false", *args]
    done = subprocess.run(
        command, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    if done.returncode != 0:
        raise GitError(done.stderr.strip() or f"git {args[0]} non riuscito")
    return done.stdout


def _unquoted(name: str) -> str:
    """Git mette tra virgolette, con le sequenze del C, i nomi che contengono virgolette o caratteri di controllo."""
    return str(ast.literal_eval(name)) if name.startswith('"') else name


def _added_lines(diff: str) -> dict[str, frozenset[int]]:
    added: dict[str, set[int]] = {}
    current: set[int] = set()
    in_header = True
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            in_header = True
        elif in_header and line.startswith(("+++ b/", '+++ "b/')):
            path = _unquoted(line[len("+++ ") :].rstrip("\t")).removeprefix("b/")
            current = added.setdefault(path, set())
        elif hunk := _HUNK.match(line):
            in_header = False
            start, count = int(hunk[1]), int(hunk[2] or 1)
            current.update(range(start, start + count))
    return {path: frozenset(lines) for path, lines in added.items()}


def _status(output: str) -> list[tuple[str, str | None]]:
    """Coppie (percorso, percorso di partenza) dall'uscita di `git diff --name-status -z`."""
    fields = iter(output.split("\0"))
    pairs: list[tuple[str, str | None]] = []
    for status in fields:
        if not status:
            continue
        first = next(fields)
        if status[0] in "RC":
            pairs.append((next(fields), first if status[0] == "R" else None))
        elif status[0] != "D":
            pairs.append((first, None if status[0] == "A" else first))
    return pairs


def _untracked(root: Path) -> list[Change]:
    changes: list[Change] = []
    for path in git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if path and (root / path).is_file():
            lines = (root / path).read_bytes().count(b"\n") + 1
            changes.append(Change(path, None, frozenset(range(1, lines + 1))))
    return changes


def _diff(root: Path, target: Sequence[str]) -> list[Change]:
    # --text: altrimenti .gitattributes potrebbe dichiarare binario un file e nasconderne le righe
    common = ("diff", "-M", "--text", "--no-ext-diff", "--no-color", "--src-prefix=a/", "--dst-prefix=b/")
    added = _added_lines(git(root, *common, "-U0", *target))
    pairs = _status(git(root, *common, "--name-status", "-z", *target))
    return [Change(path, old, added.get(path, frozenset())) for path, old in pairs]


def since(root: Path, commit: str) -> list[Change]:
    """Le modifiche tra `commit` e i file sul disco, compresi quelli non ancora aggiunti a Git."""
    return _diff(root, [commit]) + _untracked(root)


def deleted(root: Path, commit: str) -> list[str]:
    """I file che c'erano in `commit` e non ci sono più, anche perché spostati."""
    return [
        path
        for path in git(root, "diff", "--no-renames", "--diff-filter=D", "--name-only", "-z", commit).split("\0")
        if path
    ]


def staged(root: Path) -> list[Change]:
    """Le modifiche che entrerebbero nel prossimo commit."""
    return _diff(root, ["--cached"])
