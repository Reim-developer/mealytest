"""Model, validation, minimization, and equivalence tests."""

from __future__ import annotations

import pytest

from corpus import pin_lock, tiny_three, tiny_two, vending_machine
from mealytest import (
    IncompleteMachineError,
    InvalidMachineError,
    MachineBuilder,
    MealyMachine,
    NondeterminismError,
    NonMinimalMachineError,
    Transition,
    UnreachableStateError,
    distinguishing_sequence,
    equivalent,
    is_minimal,
    minimize,
    prune_unreachable,
    require_testable,
    validate,
    with_sink_state,
)


def test_builder_and_run() -> None:
    machine = vending_machine()
    assert machine.run(("coin", "select")) == ("none", "vend")
    assert machine.state_after(("coin", "refund")) == "idle"
    assert machine.run(()) == ()


def test_duplicate_transition_rejected() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("s")
    builder.add_transition("s", "a", "s", "x")
    builder.add_transition("s", "a", "s", "y")
    with pytest.raises(NondeterminismError):
        builder.build()


def test_unknown_symbols_rejected() -> None:
    with pytest.raises(InvalidMachineError):
        MealyMachine(
            states=frozenset({"s"}),
            initial="s",
            inputs=frozenset({"a"}),
            outputs=frozenset({"x"}),
            transitions=(Transition("s", "b", "s", "x"),),
        )


def test_incomplete_machine_reporting() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("s")
    builder.add_transition("s", "a", "s", "x")
    builder.add_state("t")
    machine = builder.build()
    assert not machine.is_complete()
    assert ("t", "a") in machine.missing_transitions()
    with pytest.raises(IncompleteMachineError):
        require_testable(machine)
    with pytest.raises(IncompleteMachineError):
        machine.step("t", "a")


def test_sink_completion() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("s")
    builder.add_transition("s", "a", "s", "x")
    builder.add_transition("s", "b", "t", "x")
    builder.add_transition("t", "a", "t", "x")
    machine = builder.build()
    completed = with_sink_state(machine, "sink", "x")
    assert completed.is_complete()
    assert completed.run(("b", "b")) == ("x", "x")
    assert completed.state_after(("b", "b")) == "sink"


def test_nonminimal_detection_and_minimize() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("a")
    # b and c are equivalent twins.
    builder.add_transition("a", "x", "b", "0")
    builder.add_transition("a", "y", "c", "0")
    builder.add_transition("b", "x", "a", "1")
    builder.add_transition("b", "y", "b", "0")
    builder.add_transition("c", "x", "a", "1")
    builder.add_transition("c", "y", "c", "0")
    machine = builder.build()
    assert not is_minimal(machine)
    report = validate(machine)
    assert not report.ok
    assert report.equivalent_groups == (("b", "c"),)
    with pytest.raises(NonMinimalMachineError):
        require_testable(machine)
    quotient, mapping = minimize(machine)
    assert is_minimal(quotient)
    assert len(quotient.states) == 2
    assert mapping["b"] == mapping["c"]
    assert equivalent(machine, quotient)


def test_unreachable_detection_and_prune() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("a")
    builder.add_transition("a", "x", "a", "0")
    builder.add_transition("z", "x", "z", "1")
    machine = builder.build()
    assert machine.unreachable_states() == ("z",)
    with pytest.raises(UnreachableStateError):
        require_testable(machine)
    pruned = prune_unreachable(machine)
    assert pruned.states == frozenset({"a"})


def test_equivalence_and_distinguishing() -> None:
    spec = tiny_three()
    assert equivalent(spec, spec)
    assert distinguishing_sequence(spec, "B", "C") == ("x", "x")
    assert distinguishing_sequence(spec, "A", "A") is None
    # A transfer-fault variant is not equivalent.
    builder: MachineBuilder[str, str, str] = MachineBuilder("A")
    builder.add_transition("A", "x", "C", "0")  # was B
    builder.add_transition("A", "y", "C", "1")
    builder.add_transition("B", "x", "C", "1")
    builder.add_transition("B", "y", "A", "0")
    builder.add_transition("C", "x", "A", "1")
    builder.add_transition("C", "y", "B", "0")
    assert not equivalent(spec, builder.build())


def test_corpus_machines_are_testable() -> None:
    for machine in (vending_machine(), pin_lock(), tiny_two(), tiny_three()):
        require_testable(machine)
        report = validate(machine)
        assert report.ok
        assert report.strongly_connected
