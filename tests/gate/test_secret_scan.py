"""La ricerca di chiavi nel gate e prima del commit. Le chiavi sono inventate e composte a pezzi."""

import pytest
from tests.gate.conftest import load_script

AWS_KEY = "AKIA" + "Q3EGVN7XZP2LKDWT"
PROVIDER_KEY = "sk-" + "v7Qm2LxR9tKp4WzYb8Nd3HsF"  # pragma: allowlist secret (inventata)


@pytest.mark.parametrize("key", [AWS_KEY, PROVIDER_KEY])
def test_key_in_new_code_blocks_without_being_printed(project, run_gate, key):
    project.write("memoryleakers/config.yaml", f'nome: cache\napi_key: "{key}"\n')

    outcome = run_gate()

    assert outcome.code == 1
    assert "memoryleakers/config.yaml:2" in outcome.out
    assert key not in outcome.out
    assert key not in (project.root / ".gate.log").read_text()


def test_key_already_in_the_base_does_not_block(project, run_gate):
    project.write("memoryleakers/config.yaml", f'api_key: "{AWS_KEY}"\n')
    project.publish_as_develop()
    project.write("memoryleakers/config.yaml", f'api_key: "{AWS_KEY}"\nnome: cache\n')

    assert run_gate().code == 0


def test_placeholders_do_not_block(project, run_gate):
    project.write(
        "memoryleakers/config.yaml",
        'api_key: non-una-chiave\nmaster_key: sk-1234\naltra: os.environ/OPENAI_API_KEY\nterza: "${LITELLM_KEY}"\n',
    )

    assert run_gate().code == 0


def test_before_a_commit_only_what_is_staged_counts(project, capsys):
    scan = load_script("secret_scan")
    project.write("pulito.txt", "niente da vedere\n")
    project.write("chiave.env", f"AWS_ACCESS_KEY_ID={AWS_KEY}\n")
    project.git("add", "pulito.txt")

    assert scan.main() == 0

    project.git("add", "chiave.env")
    project.write("chiave.env", "tolta dal disco ma non dal commit\n")

    assert scan.main() == 1
    printed = capsys.readouterr().out
    assert "chiave.env:1" in printed
    assert AWS_KEY not in printed


def test_git_attributes_do_not_hide_a_key(project, run_gate):
    project.write("notes.md", "prova\n")
    project.publish_as_develop()
    project.write(".gitattributes", "*.md -diff\n")
    project.write("notes.md", f"prova\n{AWS_KEY}\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "notes.md:2" in outcome.out


@pytest.mark.parametrize("name", ['con"virgolette.md', "con spazio.md", "perché.md"])
def test_unusual_file_names_do_not_hide_a_key(project, run_gate, name):
    project.write(name, "prova\n")
    project.publish_as_develop()
    project.write(name, f"prova\n{AWS_KEY}\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert f"{name}:2" in outcome.out


def test_yaml_comment_and_second_key_do_not_hide(project, run_gate):
    """Per i file YAML la libreria legge solo i valori e si ferma alla prima chiave."""
    other = AWS_KEY[:-1] + "A"
    project.write("config.yaml", f"aws: {other}  # nota\nnomi:\n  - cache\n")
    project.publish_as_develop()
    project.write("config.yaml", f"aws: {other}  # nota\nnomi:\n  - cache\n# vecchia: {AWS_KEY}\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "config.yaml:4" in outcome.out
