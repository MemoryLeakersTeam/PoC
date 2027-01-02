"""Il gate visto da chi lo lancia: codice di uscita e testo stampato."""

from tests.gate.conftest import REPO


def test_unchanged_code_is_green_in_one_line(run_gate):
    outcome = run_gate()

    assert outcome.code == 0
    assert len(outcome.out.strip().splitlines()) == 1
    assert "verde" in outcome.out


def test_new_lint_error_names_rule_file_and_line(project, run_gate):
    project.write("litellm/caching/store.py", "def double(value: int):\n    return value * 2\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py:1" in outcome.out
    assert "ANN201" in outcome.out


UNTYPED = "def double(value: int):\n    return value * 2\n"


def test_old_error_does_not_block_whoever_touches_the_file(project, run_gate):
    project.write("litellm/caching/store.py", UNTYPED)
    project.publish_as_develop()
    project.write("litellm/caching/store.py", '"""Raddoppia."""\n\n\n' + UNTYPED)

    assert run_gate().code == 0


def test_second_error_of_the_same_rule_blocks(project, run_gate):
    project.write("litellm/caching/store.py", UNTYPED)
    project.publish_as_develop()
    project.write("litellm/caching/store.py", UNTYPED + "\n\ndef triple(value: int):\n    return value * 3\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py:5 [ANN201]" in outcome.out
    assert "litellm/caching/store.py:1 [ANN201]" not in outcome.out


def test_old_error_follows_a_renamed_file(project, run_gate):
    project.write("litellm/caching/old.py", UNTYPED + "\n\nLIMIT = 10\nNAME = 'x'\n".replace("'", '"'))
    project.publish_as_develop()
    project.git("mv", "litellm/caching/old.py", "litellm/caching/new.py")

    assert run_gate().code == 0


def test_changes_not_yet_committed_or_added_are_checked(project, run_gate):
    project.write("litellm/caching/fresh.py", UNTYPED)

    assert "litellm/caching/fresh.py:1" in run_gate().out


def test_badly_formatted_file_blocks(project, run_gate):
    project.write("litellm/caching/store.py", "def double( value: int ) -> int:\n    return value * 2\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py" in outcome.out
    assert "formato" in outcome.out


def test_wrong_type_blocks(project, run_gate):
    project.write("litellm/caching/store.py", "def double(value: int) -> int:\n    return str(value * 2)\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py:2 [reportReturnType]" in outcome.out


def test_package_that_no_longer_imports_blocks(project, run_gate):
    project.write("litellm/__init__.py", "from litellm.missing import nothing\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "import" in outcome.out
    assert "litellm.missing" in outcome.out


def test_failing_cache_test_is_named(project, run_gate):
    project.write("litellm/caching/store.py", "def double(value: int) -> int:\n    return value * 3\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "tests/test_litellm/caching/test_store.py" in outcome.out
    assert "test_double" in outcome.out


def test_changed_test_outside_the_cache_is_run(project, run_gate):
    project.write("tests/test_litellm/proxy/test_spend.py", "def test_spend():\n    assert 1 == 2\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "test_spend" in outcome.out


def test_new_code_without_tests_blocks_and_lists_the_lines(project, run_gate):
    project.write(
        "litellm/caching/score.py",
        "def score(value: int) -> int:\n    total = value + 1\n    total += 2\n    return total\n",
    )

    outcome = run_gate()

    assert outcome.code == 1
    assert "copertura" in outcome.out
    assert "litellm/caching/score.py" in outcome.out


def test_new_code_with_its_test_is_green(project, run_gate):
    project.write(
        "litellm/caching/score.py",
        "def score(value: int) -> int:\n    total = value + 1\n    total += 2\n    return total\n",
    )
    project.write(
        "tests/test_litellm/caching/test_score.py",
        "from litellm.caching.score import score\n\n\ndef test_score():\n    assert score(1) == 4\n",
    )

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


def test_imported_but_uncalled_code_reports_the_lines_never_run(project, run_gate):
    project.write(
        "litellm/caching/store.py",
        "def double(value: int) -> int:\n    return value * 2\n\n\n"
        "def triple(value: int) -> int:\n    total = value\n    total += value\n    total += value\n    return total\n",
    )

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py:6" in outcome.out
    assert "6-9" in outcome.out


def test_unknown_base_branch_is_red_and_says_what_to_do(run_gate):
    outcome = run_gate("--base", "origin/che-non-esiste")

    assert outcome.code == 1
    assert "git fetch" in outcome.out


def test_api_keys_never_reach_the_tests(project, run_gate, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "valore-di-prova")
    project.write(
        "tests/test_litellm/caching/test_env.py",
        'import os\n\n\ndef test_env():\n    assert "OPENAI_API_KEY" not in os.environ\n',
    )

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


def test_a_file_in_the_project_cannot_replace_a_tool(project, run_gate):
    project.write("ruff.py", "print('[]')\n")
    project.write("litellm/caching/store.py", UNTYPED)

    outcome = run_gate()

    assert outcome.code == 1
    assert "litellm/caching/store.py:1 [ANN201]" in outcome.out


def test_changing_a_hook_runs_the_hook_tests(project, run_gate):
    project.write("tests/gate/test_empty.py", "def test_empty():\n    pass\n")
    project.write("tests/test_litellm/test_git_hooks.py", "def test_hook():\n    assert False\n")
    project.publish_as_develop()
    project.write(".githooks/pre-push", "exit 0\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "test_git_hooks.py" in outcome.out


def test_tests_cannot_read_the_keys_in_the_env_file(project, run_gate):
    project.write("litellm/__init__.py", (REPO / "litellm/__init__.py").read_text().split("from typing import (")[0])
    project.write(".gitignore", "__pycache__/\n.gate.log\n.env\n")
    project.publish_as_develop()
    project.write(".env", "PROVA_API_KEY=finta\n")
    project.write(
        "tests/test_litellm/caching/test_env.py",
        'import os\n\nimport litellm  # noqa: F401\n\n\ndef test_env():\n    assert "PROVA_API_KEY" not in os.environ\n',
    )

    assert run_gate().code == 0


def test_link_to_a_folder_does_not_stop_the_gate(project, run_gate):
    (project.root / "dati").symlink_to(project.root / "litellm", target_is_directory=True)

    assert run_gate().code == 0


def test_team_tests_are_always_run(project, run_gate):
    project.write("tests/memoryleakers/test_team.py", "def test_team():\n    assert False\n")
    project.publish_as_develop()

    outcome = run_gate()

    assert outcome.code == 1
    assert "tests/memoryleakers/test_team.py" in outcome.out
    assert "test_team" in outcome.out


def test_flaky_s3_tests_are_excluded_from_blocking(project, run_gate):
    project.write(
        "tests/test_litellm/caching/test_s3_cache.py",
        "def test_s3_cache_async_set_cache_pipeline():\n    assert False\n\n\n"
        "def test_s3_cache_concurrent_async_operations():\n    assert False\n\n\n"
        "def test_s3_cache_other():\n    assert True\n",
    )
    project.publish_as_develop()

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


def test_other_s3_cache_tests_still_block(project, run_gate):
    project.write(
        "tests/test_litellm/caching/test_s3_cache.py",
        "def test_s3_cache_async_set_cache_pipeline():\n    assert False\n\n\n"
        "def test_s3_cache_other():\n    assert False\n",
    )
    project.publish_as_develop()

    outcome = run_gate()

    assert outcome.code == 1
    assert "test_s3_cache_other" in outcome.out
    assert "test_s3_cache_async_set_cache_pipeline" not in outcome.out


def test_strict_checks_do_not_run_outside_product_code(project, run_gate):
    project.write(
        "memoryleakers/dataset/helper.py",
        "def double(value):\n    return value * 2\n\n\ndef wrong(value: int) -> int:\n    return str(value)\n",
    )

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


def test_base_lint_still_runs_outside_product_code(project, run_gate):
    project.write("memoryleakers/dataset/helper.py", 'print("ciao")\n')

    outcome = run_gate()

    assert outcome.code == 1
    assert "memoryleakers/dataset/helper.py:1 [T201]" in outcome.out


def test_strict_checks_run_on_memoryleakers_cache(project, run_gate):
    project.write(
        "memoryleakers/cache/custom.py",
        "def double(value: int):\n    return value * 2\n\n\ndef wrong(value: int) -> int:\n    return str(value)\n",
    )

    outcome = run_gate()

    assert outcome.code == 1
    assert "memoryleakers/cache/custom.py:1 [ANN201]" in outcome.out
    assert "memoryleakers/cache/custom.py:6 [reportReturnType]" in outcome.out


def test_new_code_in_memoryleakers_cache_without_tests_blocks(project, run_gate):
    project.write(
        "memoryleakers/cache/score.py",
        "def score(value: int) -> int:\n    total = value + 1\n    total += 2\n    return total\n",
    )

    outcome = run_gate()

    assert outcome.code == 1
    assert "copertura" in outcome.out
    assert "memoryleakers/cache/score.py" in outcome.out
