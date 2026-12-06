"""Conformance test for the vending controller specification.

Each generated case is a separate pytest item, complete for
implementations with at most one extra state (the default
k = 1, Wp-method). Run with --mealytest-k 2 to strengthen the
bound, or --mealytest-method hsi to generate HSI-method cases
instead; marker arguments, when present, take precedence over
the command-line options.
"""

from __future__ import annotations

import pytest

from conftest import SPEC
from mealytest import Adapter, TestCase
from mealytest.pytest_plugin import assert_conformance


@pytest.mark.conformance(SPEC)
def test_vending_conformance(
    mealytest_adapter: Adapter[str, str],
    conformance_case: TestCase[str, str],
) -> None:
    assert_conformance(mealytest_adapter, conformance_case)
