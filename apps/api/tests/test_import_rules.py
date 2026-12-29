"""Prove that the module boundaries are enforced, not just written down."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

API_ROOT = Path(__file__).parents[1]


def run_import_rules(project: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["lint-imports", "--no-cache"],
        cwd=project,
        env={**os.environ, "PYTHONPATH": str(project / "src")},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def project_copy(tmp_path: Path) -> Path:
    shutil.copytree(API_ROOT / "src", tmp_path / "src")
    shutil.copy(API_ROOT / "pyproject.toml", tmp_path)
    return tmp_path


def test_current_code_follows_the_rules(project_copy: Path) -> None:
    result = run_import_rules(project_copy)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("file", "bad_import", "broken_rule"),
    [
        ("identity/domain.py", "import fastapi", "Business rules do not import frameworks"),
        ("identity/service.py", "import redis", "Business rules do not import frameworks"),
        ("catalogue/service.py", "import sqlalchemy", "Business rules do not import frameworks"),
        (
            "catalogue/domain.py",
            "import aasan.identity.domain",
            "Identity and catalogue do not import each other",
        ),
        ("shared/paging.py", "import aasan.identity", "Shared tools do not import modules"),
    ],
)
def test_forbidden_import_is_caught(
    project_copy: Path, file: str, bad_import: str, broken_rule: str
) -> None:
    target = project_copy / "src" / "aasan" / file
    target.write_text(f"{target.read_text()}\n{bad_import}\n")

    result = run_import_rules(project_copy)

    assert result.returncode == 1, result.stdout
    assert f"{broken_rule} BROKEN" in result.stdout
