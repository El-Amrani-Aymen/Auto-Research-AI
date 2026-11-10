"""Smoke checks for the initialized project."""


def test_project_identity() -> None:
    """The project package metadata is defined for the expected application."""
    from pathlib import Path

    project_file = Path(__file__).parents[1] / "pyproject.toml"
    content = project_file.read_text(encoding="utf-8")

    assert 'name = "autoresearch-pfa"' in content
