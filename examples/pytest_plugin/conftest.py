"""Example: pytest plugin conformance tests for a vending controller.

Run from the repository root:

    uv run pytest examples/pytest_plugin -q

The specification and the implementation adapter live in
conftest.py; the marked test in test_vending_conformance.py
receives one pytest item per generated conformance case.
"""

from __future__ import annotations

import pytest

from mealytest import MachineAdapter, MachineBuilder, MealyMachine


def vending_spec() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("idle")
    builder.add_transition("idle", "coin", "paid", "none")
    builder.add_transition("idle", "select", "idle", "none")
    builder.add_transition("idle", "refund", "idle", "none")
    builder.add_transition("paid", "coin", "paid", "none")
    builder.add_transition("paid", "select", "idle", "vend")
    builder.add_transition("paid", "refund", "idle", "change")
    return builder.build()


SPEC = vending_spec()


@pytest.fixture
def mealytest_adapter() -> MachineAdapter[str, str, str]:
    # A real adapter wraps the implementation under test; this
    # example wraps the specification machine itself.
    return MachineAdapter(SPEC)
