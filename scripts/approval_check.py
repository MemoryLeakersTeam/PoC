"""Il controllo `approvazione`: chi può far entrare una pull request. Usa solo la libreria standard.

Gira su GitHub nella versione di `develop`, con i dati della pull request letti dall'API: chi apre
una pull request non può allentare la regola che la blocca. I ruoli sono quelli di
`.github/ruoli.yml` nel repository `Documenti`.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

VERIFIER = "Verificatore"
ADMINISTRATOR = "Amministratore"

# Ciò che decide l'esito del gate o istruisce gli agenti: lo cambia solo l'Amministratore.
_GATE_FILES = re.compile(
    r"""
      \.github/ | \.githooks/ | \.claude/ | scripts/ | tests/gate/ | tests/documentation_tests/
    | Makefile$ | (?:.*/)?\.gitattributes$
    | (?:.*/)?(?:AGENTS|CLAUDE|GEMINI)\.md$
    | (?:.*/)?\.?ruff[^/]*\.toml$
    | (?:.*/)?pyrightconfig\.json$
    | ui/litellm-dashboard/(?:.*/)?(?:eslint|vitest)[^/]*$
    | ui/litellm-dashboard/(?:tsconfig\.json|\.prettier[^/]*)$
    """,
    re.VERBOSE,
)


def is_gate_file(path: str) -> bool:
    return _GATE_FILES.match(path) is not None


def _with_role(roles: Mapping[str, Sequence[Mapping[str, str]]], role: str) -> dict[str, str]:
    """I login di chi ha un ruolo: minuscolo → come si scrive."""
    return {member["login"].lower(): member["login"] for member in roles["membri"] if member["ruolo"] == role}


def _last_reviews(reviews: Sequence[Mapping]) -> dict[str, Mapping]:
    """L'ultima review di ogni persona. Un commento non annulla l'approvazione di prima."""
    last: dict[str, Mapping] = {}
    for review in sorted(reviews, key=lambda item: item.get("submitted_at") or ""):
        if review.get("user") and review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            last[review["user"]["login"].lower()] = review
    return last


def _approval_problems(pr: Mapping, reviews: Sequence[Mapping], verifiers: Mapping[str, str]) -> list[str]:
    author, head = pr["user"]["login"].lower(), pr["head"]["sha"]
    allowed = {login: name for login, name in verifiers.items() if login != author}
    last = {login: review for login, review in _last_reviews(reviews).items() if login in allowed}
    problems = [
        f"@{allowed[login]} ha chiesto modifiche: serve una sua nuova review."
        for login, review in last.items()
        if review["state"] == "CHANGES_REQUESTED"
    ]
    approved = [review for review in last.values() if review["state"] == "APPROVED"]
    if not any(review["commit_id"] == head for review in approved):
        names = " o ".join(f"@{name}" for name in allowed.values()) or "nessuno in ruoli.yml"
        reason = "L'approvazione riguarda un commit precedente" if approved else "Manca l'approvazione"
        problems.append(f"{reason}: serve quella di un Verificatore diverso dall'autore, sull'ultimo commit ({names}).")
    return problems


def find_problems(
    pr: Mapping, reviews: Sequence[Mapping], files: Sequence[Mapping[str, str]], roles: Mapping
) -> list[str]:
    problems = _approval_problems(pr, reviews, _with_role(roles, VERIFIER))
    if pr["base"]["ref"] == "main":
        same_repository = (pr["head"]["repo"] or {}).get("full_name") == pr["base"]["repo"]["full_name"]
        if pr["head"]["ref"] != "develop" or not same_repository:
            problems.append("In `main` si entra solo da `develop`: cambia il ramo di destinazione.")
        return problems

    if len(files) != pr["changed_files"]:
        problems.append("GitHub non elenca tutti i file modificati: dividi la pull request in parti più piccole.")
    paths = {file[key] for file in files for key in ("filename", "previous_filename") if file.get(key)}
    touched = sorted(path for path in paths if is_gate_file(path))
    administrators = _with_role(roles, ADMINISTRATOR)
    if touched and pr["user"]["login"].lower() not in administrators:
        names = ", ".join(f"@{name}" for name in administrators.values())
        listed = ", ".join(f"`{path}`" for path in touched)
        problems.append(
            f"Il gate lo cambia solo l'Amministratore ({names}), con una PR a parte. Qui cambiano: {listed}."
        )
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Controlla approvazione, ruoli e rami di una pull request.")
    for name in ("pr", "reviews", "files", "roles"):
        parser.add_argument(f"--{name}", type=Path, required=True, help="file JSON")
    arguments = parser.parse_args(argv)
    data = [json.loads(path.read_text(encoding="utf-8")) for path in vars(arguments).values()]
    problems = find_problems(*data)
    if problems:
        print("❌ La pull request non si può unire:")
        print("\n".join(f"- {problem}" for problem in problems))
        return 1
    print("✅ Approvata da un Verificatore; ruoli e rami sono a posto.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
