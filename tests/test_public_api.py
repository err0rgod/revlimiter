"""Tests for the public package surface: __all__, __version__, and exceptions."""

import importlib
import tomllib
from pathlib import Path

import pytest

import revlimiter
from revlimiter import (
    InvalidConfigurationError,
    RevlimiterError,
    UnknownAlgorithmError,
)

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


@pytest.mark.parametrize("name", revlimiter.__all__)
def test_all_names_importable_from_package_root(name: str) -> None:
    package = importlib.import_module("revlimiter")
    assert getattr(package, name) is not None


def test_all_matches_expected_public_surface() -> None:
    assert set(revlimiter.__all__) == {
        "InvalidConfigurationError",
        "LeakyBucket",
        "RateLimitManager",
        "RevlimiterError",
        "TokenBucket",
        "UnknownAlgorithmError",
    }


def test_version_matches_pyproject() -> None:
    with PYPROJECT.open("rb") as handle:
        metadata = tomllib.load(handle)
    assert revlimiter.__version__ == metadata["project"]["version"]


def test_error_hierarchy_inherits_value_error() -> None:
    assert issubclass(RevlimiterError, ValueError)
    for error in (InvalidConfigurationError, UnknownAlgorithmError):
        assert issubclass(error, RevlimiterError)
        assert issubclass(error, ValueError)


def test_exceptions_module_importable_directly() -> None:
    module = importlib.import_module("revlimiter.exceptions")
    assert module.RevlimiterError is RevlimiterError
    assert module.InvalidConfigurationError is InvalidConfigurationError
    assert module.UnknownAlgorithmError is UnknownAlgorithmError
