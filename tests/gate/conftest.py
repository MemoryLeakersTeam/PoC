"""Un piccolo repository Git su cui provare il gate come lo userebbe una persona."""

import importlib.util
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[2]
CONFIGS = ("ruff.toml", "ruff-strict.toml", "pyrightconfig.json")
CIRCULAR = "tests/documentation_tests/test_circular_imports.py"


def load_script(name: str) -> ModuleType:
    """Carica uno script di `scripts/`, che non è un pacchetto."""
    if name in sys.modules:
        return sys.modules[name]
    sys.path.insert(0, str(REPO / "scripts"))
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class Project:
    root: Path

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, message: str = "test: change") -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def publish_as_develop(self) -> None:
        """Il commit attuale diventa `origin/develop`."""
        self.commit("chore: base")
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    root = tmp_path.resolve() / "repo"
    root.mkdir()
    repo = Project(root)
    repo.git("init", "-q", "-b", "develop")
    for key, value in (("user.name", "Prova"), ("user.email", "prova@example.com"), ("commit.gpgsign", "false")):
        repo.git("config", key, value)
    repo.git("config", "core.hooksPath", "/dev/null")
    for config in (*CONFIGS, CIRCULAR):
        (root / config).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / config, root / config)
    repo.write(".gitignore", "__pycache__/\n.gate.log\n")
    repo.write("litellm/__init__.py", "")
    repo.write("litellm/caching/__init__.py", "")
    repo.write("litellm/caching/store.py", "def double(value: int) -> int:\n    return value * 2\n")
    repo.write(
        "tests/test_litellm/caching/test_store.py",
        "from litellm.caching.store import double\n\n\ndef test_double():\n    assert double(2) == 4\n",
    )
    repo.publish_as_develop()
    monkeypatch.chdir(root)
    return repo


@dataclass(frozen=True)
class Outcome:
    code: int
    out: str


@pytest.fixture
def run_gate(project: Project, capsys: pytest.CaptureFixture[str]) -> Callable[..., Outcome]:
    gate = load_script("gate")

    def run(*args: str) -> Outcome:
        code = gate.main(list(args))
        return Outcome(code, capsys.readouterr().out)

    return run
