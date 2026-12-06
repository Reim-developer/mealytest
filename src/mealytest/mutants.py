"""Mutant generation and kill-rate evaluation.

The fault domain for a specification with n states and bound k
covers complete deterministic implementations with at most n + k
states. The mutant engine enumerates representative faulty
implementations in three classes:

- output faults: one transition emits a different output;
- transfer faults: one transition moves to a different state;
- extra-state faults: one state is split into two; a redirected
  incoming transition enters the new state, which mimics the
  original except on one input (output or transfer divergence).

A mutant is killed by a suite when the suite fails it. Equivalent
mutants (behaviorally identical to the specification) are excluded
from kill-rate denominators: no suite can kill them, by definition.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Generic, cast

from mealytest.model import (
    InputT,
    MealyMachine,
    OutputT,
    StateT,
    Transition,
    sorted_symbols,
    equivalent,
)
from mealytest.suites import MachineAdapter, TestSuite, run_suite


class MutantKind(Enum):
    OUTPUT = "output"
    TRANSFER = "transfer"
    EXTRA_STATE = "extra-state"


@dataclass(frozen=True)
class Mutant:
    """A faulty implementation derived from a specification."""

    kind: MutantKind
    description: str
    machine: MealyMachine[object, object, object]
    extra_states: int


@dataclass(frozen=True)
class KillReport:
    """Mutant kill statistics for one suite."""

    total: int
    equivalent: int
    killed: int
    survivors: tuple[Mutant, ...]

    @property
    def kill_rate(self) -> float:
        denominator = self.total - self.equivalent
        if denominator == 0:
            return 1.0
        return self.killed / denominator


def _rebuild(
    machine: MealyMachine[StateT, InputT, OutputT],
    transitions: Sequence[Transition[StateT, InputT, OutputT]],
    states: frozenset[StateT] | None = None,
) -> MealyMachine[StateT, InputT, OutputT]:
    return MealyMachine(
        states=machine.states if states is None else states,
        initial=machine.initial,
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=tuple(transitions),
    )


def _as_object_machine(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> MealyMachine[object, object, object]:
    return MealyMachine(
        states=frozenset(machine.states),
        initial=machine.initial,
        inputs=frozenset(machine.inputs),
        outputs=frozenset(machine.outputs),
        transitions=tuple(
            Transition(
                source=tr.source, input=tr.input, target=tr.target, output=tr.output
            )
            for tr in machine.transitions
        ),
    )


def output_mutants(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Iterator[Mutant]:
    """All single-transition output faults."""
    outputs = sorted_symbols(machine.outputs)
    for tr in machine.transitions:
        for alt in outputs:
            if alt == tr.output:
                continue
            changed = [
                Transition(
                    source=t.source,
                    input=t.input,
                    target=t.target,
                    output=alt if t is tr else t.output,
                )
                for t in machine.transitions
            ]
            yield Mutant(
                kind=MutantKind.OUTPUT,
                description=(
                    f"output fault: ({tr.source!r}, {tr.input!r}) "
                    f"emits {alt!r} instead of {tr.output!r}"
                ),
                machine=_as_object_machine(_rebuild(machine, changed)),
                extra_states=0,
            )


def transfer_mutants(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Iterator[Mutant]:
    """All single-transition transfer faults."""
    states = sorted_symbols(machine.states)
    for tr in machine.transitions:
        for alt in states:
            if alt == tr.target:
                continue
            changed = [
                Transition(
                    source=t.source,
                    input=t.input,
                    target=alt if t is tr else t.target,
                    output=t.output,
                )
                for t in machine.transitions
            ]
            yield Mutant(
                kind=MutantKind.TRANSFER,
                description=(
                    f"transfer fault: ({tr.source!r}, {tr.input!r}) "
                    f"moves to {alt!r} instead of {tr.target!r}"
                ),
                machine=_as_object_machine(_rebuild(machine, changed)),
                extra_states=0,
            )


def extra_state_mutants(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Iterator[Mutant]:
    """Single-extra-state mutants by state splitting.

    For each state s, divergence input a*, and divergence (output or
    transfer), and each incoming transition redirected to enter the
    split copy s', one mutant is generated. The split copy is named
    by a tuple marker so it cannot collide with specification
    states of any type.
    """
    states = sorted_symbols(machine.states)
    outputs = sorted_symbols(machine.outputs)
    symbols = sorted_symbols(machine.inputs)
    incoming: dict[StateT, list[Transition[StateT, InputT, OutputT]]] = {
        s: [] for s in states
    }
    for tr in machine.transitions:
        incoming[tr.target].append(tr)
    for state in states:
        if not incoming[state]:
            continue
        split_name: object = ("__mealytest_split__", state)
        for entry in incoming[state]:
            for diverge_input in symbols:
                original = machine.transition(state, diverge_input)
                if original is None:  # pragma: no cover - complete machines only
                    continue
                divergences: list[tuple[StateT, OutputT, str]] = []
                for alt_out in outputs:
                    if alt_out != original.output:
                        divergences.append(
                            (
                                original.target,
                                alt_out,
                                f"emits {alt_out!r} instead of {original.output!r}",
                            )
                        )
                for alt_target in states:
                    if alt_target != original.target:
                        divergences.append(
                            (
                                alt_target,
                                original.output,
                                f"moves to {alt_target!r} instead of "
                                f"{original.target!r}",
                            )
                        )
                for div_target, div_output, div_text in divergences:
                    changed: list[Transition[object, object, object]] = []
                    for t in machine.transitions:
                        target: object = t.target
                        if t is entry:
                            target = split_name
                        changed.append(
                            Transition(
                                source=t.source,
                                input=t.input,
                                target=target,
                                output=t.output,
                            )
                        )
                    for symbol in symbols:
                        base = machine.transition(state, symbol)
                        if base is None:  # pragma: no cover
                            continue
                        if symbol == diverge_input:
                            changed.append(
                                Transition(
                                    source=split_name,
                                    input=symbol,
                                    target=div_target,
                                    output=div_output,
                                )
                            )
                        else:
                            changed.append(
                                Transition(
                                    source=split_name,
                                    input=symbol,
                                    target=base.target,
                                    output=base.output,
                                )
                            )
                    mutant_machine = MealyMachine(
                        states=frozenset(machine.states) | {split_name},
                        initial=machine.initial,
                        inputs=frozenset(machine.inputs),
                        outputs=frozenset(machine.outputs),
                        transitions=tuple(changed),
                    )
                    yield Mutant(
                        kind=MutantKind.EXTRA_STATE,
                        description=(
                            f"extra-state fault: split of {state!r} entered via "
                            f"({entry.source!r}, {entry.input!r}); on "
                            f"{diverge_input!r} it {div_text}"
                        ),
                        machine=mutant_machine,
                        extra_states=1,
                    )


def generate_mutants(
    machine: MealyMachine[StateT, InputT, OutputT],
    max_extra_states: int = 1,
) -> tuple[Mutant, ...]:
    """All mutants in the fault domain up to ``max_extra_states``.

    Output and transfer faults are always included. Extra-state
    mutants are included when ``max_extra_states >= 1``.
    """
    mutants: list[Mutant] = []
    mutants.extend(output_mutants(machine))
    mutants.extend(transfer_mutants(machine))
    if max_extra_states >= 1:
        mutants.extend(extra_state_mutants(machine))
    return tuple(mutants)


class _MutantAdapter(Generic[InputT, OutputT]):
    """Adapter bridge for mutant machines.

    Mutant machines store symbols as ``object`` because split states
    are marker tuples outside the specification state type. Inputs
    fed to a mutant always come from the specification alphabet and
    outputs always come from the specification output alphabet, by
    construction of the mutant generators; the casts at this single
    boundary record that invariant.
    """

    def __init__(self, machine: MealyMachine[object, object, object]) -> None:
        self._inner = MachineAdapter(machine)

    def reset(self) -> None:
        self._inner.reset()

    def step(self, symbol: InputT) -> OutputT:
        return cast("OutputT", self._inner.step(cast("object", symbol)))


def evaluate_kill(
    spec: MealyMachine[StateT, InputT, OutputT],
    suite: TestSuite[InputT, OutputT],
    mutants: Sequence[Mutant],
) -> KillReport:
    """Run a suite against mutants and compute the kill rate.

    Mutants behaviorally equivalent to the specification are counted
    separately and excluded from the denominator.
    """
    spec_as_object = _as_object_machine(spec)
    killed = 0
    equivalent_count = 0
    survivors: list[Mutant] = []
    for mutant in mutants:
        if equivalent(spec_as_object, mutant.machine):
            equivalent_count += 1
            continue
        result = run_suite(suite, _MutantAdapter[InputT, OutputT](mutant.machine))
        if result.passed:
            survivors.append(mutant)
        else:
            killed += 1
    return KillReport(
        total=len(mutants),
        equivalent=equivalent_count,
        killed=killed,
        survivors=tuple(survivors),
    )
