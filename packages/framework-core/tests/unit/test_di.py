"""Unit tests for framework.di.depends — the Depends marker class."""

from __future__ import annotations

from framework.di.depends import Depends


def _provider_a() -> int:
    return 42


def _provider_b() -> str:
    return "hello"


class TestDepends:
    def test_basic_construction(self) -> None:
        dep = Depends(_provider_a)
        assert dep.dependency is _provider_a
        assert dep.use_cache is True

    def test_no_cache_flag(self) -> None:
        dep = Depends(_provider_a, use_cache=False)
        assert dep.use_cache is False

    def test_repr_contains_callable_name(self) -> None:
        dep = Depends(_provider_a)
        assert "_provider_a" in repr(dep)

    def test_equality_same_callable(self) -> None:
        a = Depends(_provider_a)
        b = Depends(_provider_a)
        assert a == b

    def test_equality_different_callable(self) -> None:
        a = Depends(_provider_a)
        b = Depends(_provider_b)
        assert a != b

    def test_equality_different_cache_flag(self) -> None:
        a = Depends(_provider_a, use_cache=True)
        b = Depends(_provider_a, use_cache=False)
        assert a != b

    def test_hashable(self) -> None:
        dep = Depends(_provider_a)
        s: set[Depends] = {dep}
        assert dep in s

    def test_not_equal_to_non_depends(self) -> None:
        dep = Depends(_provider_a)
        result = dep.__eq__("not a depends")
        assert result is NotImplemented
