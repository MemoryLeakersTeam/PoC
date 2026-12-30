"""Il gate quando una modifica tocca la dashboard. Servono le sue dipendenze (`npm ci`)."""

import os
import shutil
from pathlib import Path

import pytest
from tests.gate.conftest import REPO

UI = "ui/litellm-dashboard"
MODULES = Path(os.environ.get("GATE_UI_MODULES", REPO / UI / "node_modules"))
CONFIGS = ("eslint.config.mjs", "tsconfig.json", "vitest.config.ts", ".prettierrc", ".prettierignore")

ADD = "export const add = (a: number, b: number): number => a + b;\n"
ADD_TEST = """import { expect, it } from "vitest";
import { add } from "./add";

it("adds", () => {
  expect(add(1, 2)).toBe(3);
});
"""

needs_modules = pytest.mark.skipif(not MODULES.is_dir(), reason="dipendenze della dashboard non installate")


@pytest.fixture
def dashboard(project):
    for config in CONFIGS:
        (project.root / UI).mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / UI / config, project.root / UI / config)
    project.write(f"{UI}/package.json", '{\n  "private": true,\n  "scripts": { "build": "node build.mjs" }\n}\n')
    project.write(f"{UI}/build.mjs", 'import "node:fs";\n')
    project.write(f"{UI}/tests/setupTests.ts", "export {};\n")
    project.write(f"{UI}/src/lib/add.ts", ADD)
    project.write(f"{UI}/src/lib/add.test.ts", ADD_TEST)
    project.write(".gitignore", "__pycache__/\n.gate.log\nnode_modules\n")
    project.publish_as_develop()
    return project


@pytest.fixture
def ready(dashboard):
    (dashboard.root / UI / "node_modules").symlink_to(MODULES)
    return dashboard


def test_missing_dependencies_are_red_and_say_what_to_run(dashboard, run_gate):
    dashboard.write(f"{UI}/src/lib/add.ts", ADD + "\n// nota\n")

    outcome = run_gate()

    assert outcome.code == 1
    assert "npm ci" in outcome.out


def test_untouched_dashboard_needs_no_dependencies(dashboard, run_gate):
    dashboard.write("README.md", "# Prova\n")

    assert run_gate().code == 0


@needs_modules
def test_tested_change_is_green(ready, run_gate):
    ready.write(f"{UI}/src/lib/add.ts", ADD + "\nexport const next = (a: number): number => add(a, 1);\n")
    ready.write(
        f"{UI}/src/lib/add.test.ts",
        ADD_TEST.replace("{ add }", "{ add, next }") + '\nit("increments", () => {\n  expect(next(1)).toBe(2);\n});\n',
    )

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


@needs_modules
def test_format_lint_and_type_errors_are_listed(ready, run_gate):
    ready.write(
        f"{UI}/src/lib/add.ts",
        ADD + 'export const load = (a: any) => fetch(a);\nexport const wrong: number = "x"\n',
    )

    out = run_gate().out

    assert f"{UI}/src/lib/add.ts [formato]" in out
    assert f"{UI}/src/lib/add.ts:2 [no-restricted-syntax]" in out
    assert f"{UI}/src/lib/add.ts:2 [@typescript-eslint/no-explicit-any]" in out
    assert f"{UI}/src/lib/add.ts:3 [TS2322]" in out


@needs_modules
def test_old_lint_and_type_errors_do_not_block(ready, run_gate):
    old = 'export const wrong: number = "x";\nexport const load = (a: any) => a;\n'
    ready.write(f"{UI}/src/lib/old.ts", old)
    ready.publish_as_develop()
    ready.write(f"{UI}/src/lib/old.ts", "// nota\n" + old)

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


@needs_modules
def test_type_error_caused_in_an_untouched_file_blocks(ready, run_gate):
    ready.write(f"{UI}/src/lib/use.ts", 'import { add } from "./add";\n\nexport const three = add(1, 2);\n')
    ready.publish_as_develop()
    ready.write(f"{UI}/src/lib/add.ts", ADD.replace("b: number)", "b: string)").replace("a + b", "a + Number(b)"))

    assert f"{UI}/src/lib/use.ts:3 [TS2345]" in run_gate().out


@needs_modules
def test_broken_behaviour_and_missing_coverage_block(ready, run_gate):
    ready.write(f"{UI}/src/lib/add.ts", ADD.replace("a + b", "a - b"))
    assert "add.test.ts" in run_gate().out

    ready.write(f"{UI}/src/lib/add.ts", ADD)
    ready.write(
        f"{UI}/src/app/(dashboard)/costs/total.ts",
        "export const total = (values: number[]): number => {\n  const sum = values.length;\n  return sum;\n};\n",
    )
    out = run_gate().out
    assert "copertura" in out
    assert f"{UI}/src/app/(dashboard)/costs/total.ts" in out


@needs_modules
def test_covered_file_in_a_folder_with_parentheses_is_green(ready, run_gate):
    folder = f"{UI}/src/app/(dashboard)/costs"
    ready.write(f"{folder}/add.ts", ADD)
    ready.write(f"{folder}/add.test.ts", ADD_TEST)

    outcome = run_gate()

    assert outcome.code == 0, outcome.out


@needs_modules
def test_failed_build_blocks(ready, run_gate):
    ready.write(f"{UI}/build.mjs", 'throw new Error("pagina non costruibile");\n')

    outcome = run_gate()

    assert outcome.code == 1
    assert "compilazione" in outcome.out
    assert "pagina non costruibile" in outcome.out


@needs_modules
def test_deleting_a_file_still_in_use_is_red(ready, run_gate):
    ready.write(f"{UI}/src/lib/use.ts", 'import { add } from "./add";\n\nexport const three = add(1, 2);\n')
    ready.publish_as_develop()
    (ready.root / UI / "src/lib/add.ts").unlink()
    (ready.root / UI / "src/lib/add.test.ts").unlink()

    outcome = run_gate()

    assert outcome.code == 1
    assert "src/lib/use.ts:1 [TS2307]" in outcome.out


@needs_modules
def test_leftovers_of_an_old_build_do_not_count(ready, run_gate):
    ready.write(".gitignore", "__pycache__/\n.gate.log\nnode_modules\n.next\n")
    ready.publish_as_develop()
    ready.write(
        f"{UI}/.next/types/validator.ts", 'import * as page from "../../src/app/tolta/page.js";\n\nexport { page };\n'
    )
    ready.write(f"{UI}/src/lib/add.ts", "// Somma.\n" + ADD)

    assert run_gate().code == 0
