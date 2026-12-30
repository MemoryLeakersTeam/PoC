"""Chi può far entrare una modifica: le regole del controllo `approvazione`."""

import json

import pytest
from tests.gate.conftest import load_script

HEAD = "a" * 40
ROLES = {
    "sprint": {"inizio": "2026-12-15", "fine": "2026-12-28"},
    "membri": [
        {"login": "Ada", "nome": "Ada", "ruolo": "Amministratore"},
        {"login": "Vera", "nome": "Vera", "ruolo": "Verificatore"},
        {"login": "Vito", "nome": "Vito", "ruolo": "Verificatore"},
        {"login": "Pino", "nome": "Pino", "ruolo": "Programmatore"},
    ],
}


def review(login, state="APPROVED", commit=HEAD, at="2026-12-20T10:00:00Z"):
    return {"user": {"login": login}, "state": state, "commit_id": commit, "submitted_at": at}


@pytest.fixture
def check(tmp_path, capsys):
    approval = load_script("approval_check")

    def run(
        author="Pino", reviews=(), files=("litellm/caching/a.py",), base="develop", head="feat/x", fork=False, hidden=0
    ):
        data = {
            "pr": {
                "user": {"login": author},
                "changed_files": len(files) + hidden,
                "base": {"ref": base, "repo": {"full_name": "MemoryLeakersTeam/PoC"}},
                "head": {
                    "ref": head,
                    "sha": HEAD,
                    "repo": {"full_name": "altri/PoC" if fork else "MemoryLeakersTeam/PoC"},
                },
            },
            "reviews": list(reviews),
            "files": [file if isinstance(file, dict) else {"filename": file} for file in files],
            "roles": ROLES,
        }
        arguments = []
        for name, value in data.items():
            path = tmp_path / f"{name}.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            arguments += [f"--{name}", str(path)]
        code = approval.main(arguments)
        return code, capsys.readouterr().out

    return run


def test_approval_of_a_verifier_passes(check):
    assert check(reviews=[review("Vera")])[0] == 0


def test_login_case_does_not_matter(check):
    assert check(reviews=[review("vera")])[0] == 0


def test_no_review_is_red_and_names_the_verifiers(check):
    code, out = check()
    assert code == 1
    assert "Vera" in out and "Vito" in out


def test_approval_of_someone_else_is_not_enough(check):
    assert check(reviews=[review("Ada")])[0] == 1


def test_a_verifier_cannot_approve_their_own_work(check):
    assert check(author="Vera", reviews=[review("Vera")])[0] == 1
    assert check(author="Vera", reviews=[review("Vito")])[0] == 0


def test_approval_of_an_older_commit_is_not_enough(check):
    assert check(reviews=[review("Vera", commit="b" * 40)])[0] == 1


def test_the_last_review_of_each_person_counts(check):
    approved = review("Vera", at="2026-12-20T10:00:00Z")
    changes = review("Vera", state="CHANGES_REQUESTED", at="2026-12-20T11:00:00Z")
    comment = review("Vera", state="COMMENTED", at="2026-12-20T12:00:00Z")

    assert check(reviews=[approved, changes])[0] == 1
    assert check(reviews=[changes, {**approved, "submitted_at": "2026-12-20T13:00:00Z"}])[0] == 0
    assert check(reviews=[approved, comment])[0] == 0


def test_one_verifier_asking_for_changes_stops_the_other_approval(check):
    assert check(reviews=[review("Vera"), review("Vito", state="CHANGES_REQUESTED")])[0] == 1


@pytest.mark.parametrize(
    "path",
    [
        "scripts/gate.py",
        "scripts/gate_checks/python.py",
        "scripts/approval_check.py",
        "scripts/secret_scan.py",
        "scripts/argparse.py",  # il gate importa da qui: prenderebbe il posto del modulo vero
        ".gitattributes",
        "Makefile",
        "tests/documentation_tests/test_circular_imports.py",
        "tests/gate/test_gate.py",
        ".github/workflows/gate.yml",
        ".githooks/pre-push",
        ".claude/settings.json",
        "AGENTS.md",
        "ruff-strict.toml",
        "pyrightconfig.json",
        "litellm/caching/ruff.toml",
        "ui/litellm-dashboard/eslint.config.mjs",
    ],
)
def test_only_the_administrator_changes_the_gate(check, path):
    code, out = check(reviews=[review("Vera")], files=[path])
    assert code == 1
    assert path in out
    assert check(author="Ada", reviews=[review("Vera")], files=[path])[0] == 0


def test_moving_a_gate_file_away_counts_as_changing_it(check):
    moved = {"filename": "docs/vecchio.py", "previous_filename": "scripts/gate.py"}
    assert check(reviews=[review("Vera")], files=[moved])[0] == 1


def test_an_incomplete_list_of_files_is_red(check):
    """GitHub elenca al massimo 3000 file: uno del gate potrebbe restare fuori."""
    assert check(reviews=[review("Vera")], hidden=1)[0] == 1


def test_main_accepts_only_develop(check):
    assert check(base="main", head="feature/x", reviews=[review("Vera")])[0] == 1
    assert check(base="main", head="develop", reviews=[review("Vera")])[0] == 0
    assert check(base="main", head="develop", fork=True, reviews=[review("Vera")])[0] == 1


def test_a_release_does_not_ask_again_who_changed_the_gate(check):
    """Le modifiche al gate arrivate in develop sono già passate da questo controllo."""
    assert check(base="main", head="develop", reviews=[review("Vera")], files=["scripts/gate.py"])[0] == 0
