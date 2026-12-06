"""Regression 001: single-state specifications produced empty suites.

Bug: for a one-state machine there are no state pairs, so the
characterization set came out empty and both suite generators
produced zero test cases. Every mutant survived (kill rate 0.0),
silently voiding the completeness guarantee for the smallest
possible specification.

Fix: the characterization set of a single-state machine is {ε}
(the empty sequence), and likewise for its partial set. Suites
then explore P . Sigma^<=(k+1), which decides equivalence for
implementations within the fault domain.

Teeth: on the unfixed code, characterization_set returns
frozenset() and the kill-rate assertions below fail with 0.0.
"""

from __future__ import annotations

from mealytest import (
    MachineBuilder,
    MealyMachine,
    characterization_set,
    evaluate_kill,
    generate_mutants,
    partial_characterization_sets,
    w_method_suite,
    wp_method_suite,
)


def _single_state() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("only")
    builder.add_transition("only", "a", "only", "x")
    builder.add_transition("only", "b", "only", "y")
    return builder.build()


def test_single_state_characterization_set_is_epsilon() -> None:
    machine = _single_state()
    assert characterization_set(machine) == frozenset({()})
    assert partial_characterization_sets(machine) == {"only": frozenset({()})}


def test_single_state_suites_are_nonempty_and_complete() -> None:
    machine = _single_state()
    for suite in (w_method_suite(machine, 1), wp_method_suite(machine, 1)):
        assert len(suite) > 0
        report = evaluate_kill(
            machine, suite, generate_mutants(machine, max_extra_states=1)
        )
        assert report.kill_rate == 1.0, report.survivors
