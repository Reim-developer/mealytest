"""Regression 003: Moore suite generation on a specification
whose Mealy conversion is not minimal.

Bug class: generating a Moore suite by converting to a Mealy
machine and applying the W/Wp/HSI construction directly. The
converted machine of a minimal Moore machine need not be minimal:
states distinguished only by their own output (lambda(p) !=
lambda(q), identical futures) are equivalent after conversion,
because the converted output function lambda'(s, a) =
lambda(delta(s, a)) never observes a state's own output. The
characterization-set construction then fails (no characterization
set exists for a non-minimal machine), and a suite built without
the initial-output check cannot detect a wrong initial output at
all.

Witness machine (below): A (output "0") and B (output "1") have
identical transition behavior. The Moore machine is minimal; the
converted Mealy machine identifies A and B.

Fix: the Moore suite is the initial-output check (attached to
every case) together with a k'-complete Mealy suite for the
minimized converted machine, k' = k + n - n' (n' = minimized
state count). Moore behavior decomposes as (initial output,
converted behavior), so an implementation with at most n + k
states passes if and only if its initial output matches and its
Mealy behavior is equivalent to the minimized conversion.

Teeth: on the naive construction, suite generation raises
NonMinimalMachineError for the witness (asserted below via
require_testable on the conversion), and an implementation with
a wrong initial output but correct converted behavior passes any
suite without the initial-output check (asserted below).
"""

from __future__ import annotations

import pytest
from mealytest import (
    MooreMachine,
    MooreMachineAdapter,
    MooreMachineBuilder,
    NonMinimalMachineError,
    evaluate_kill,
    generate_mutants,
    hsi_method_suite,
    is_minimal,
    require_testable,
    run_suite,
    w_method_suite,
    wp_method_suite,
)


def _witness() -> MooreMachine[str, str, str]:
    builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder("A", "0")
    builder.add_state("B", "1")
    builder.add_transition("A", "x", "A")
    builder.add_transition("A", "y", "B")
    builder.add_transition("B", "x", "A")
    builder.add_transition("B", "y", "B")
    return builder.build()


class _WrongInitialAdapter:
    """Correct converted behavior, wrong initial output."""

    def __init__(self, machine: MooreMachine[str, str, str]) -> None:
        self._inner = MooreMachineAdapter(machine)

    def reset(self) -> None:
        self._inner.reset()

    def initial_output(self) -> str:
        return "1"

    def step(self, symbol: str) -> str:
        return self._inner.step(symbol)


def test_naive_conversion_is_not_testable() -> None:
    machine = _witness()
    assert is_minimal(machine)
    assert not is_minimal(machine.to_mealy())
    with pytest.raises(NonMinimalMachineError):
        require_testable(machine.to_mealy())


def test_moore_suites_generate_and_pass() -> None:
    machine = _witness()
    for suite in (
        w_method_suite(machine, 0),
        wp_method_suite(machine, 1),
        hsi_method_suite(machine, 1),
    ):
        assert run_suite(suite, MooreMachineAdapter(machine)).passed
        assert all(
            case.initial_expected == "0" for case in suite.cases
        )


def test_wrong_initial_output_is_detected() -> None:
    machine = _witness()
    suite = wp_method_suite(machine, 1)
    result = run_suite(suite, _WrongInitialAdapter(machine))
    assert not result.passed
    assert all(f.first_mismatch == -1 for f in result.failures)


def test_mutant_kill_is_complete() -> None:
    machine = _witness()
    for k in (0, 1):
        mutants = generate_mutants(machine, max_extra_states=k)
        report = evaluate_kill(machine, hsi_method_suite(machine, k), mutants)
        assert report.kill_rate == 1.0, report.survivors[:3]
