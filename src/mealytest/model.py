"""Typed Mealy- and Moore-machine models, validation, minimization,
and equivalence.

A Mealy machine is a tuple (S, s0, Sigma, Gamma, delta, lambda)
where delta: S x Sigma -> S is the transition function and
lambda: S x Sigma -> Gamma is the output function. A Moore machine
has the same shape with lambda: S -> Gamma: the output depends
only on the current state. Machines in this library are
deterministic; completeness (delta defined on every state/input
pair) is required for test-suite generation and is checked
explicitly rather than assumed.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Generic, TypeVar, overload

from mealytest.errors import (
    IncompleteMachineError,
    InvalidMachineError,
    NondeterminismError,
    NonMinimalMachineError,
    UnreachableStateError,
)

StateT = TypeVar("StateT", bound=Hashable)
InputT = TypeVar("InputT", bound=Hashable)
OutputT = TypeVar("OutputT", bound=Hashable)


@dataclass(frozen=True)
class Transition(Generic[StateT, InputT, OutputT]):
    """One transition: in ``source`` on ``input``, emit ``output`` and
    move to ``target``."""

    source: StateT
    input: InputT
    target: StateT
    output: OutputT


@dataclass(frozen=True)
class MealyMachine(Generic[StateT, InputT, OutputT]):
    """A deterministic Mealy machine.

    Construction validates structural well-formedness: the initial
    state and every transition endpoint belong to the declared state
    set, every transition input/output belongs to the declared
    alphabets, and no (state, input) pair has two transitions.
    Completeness, minimality, and reachability are separate checks
    (see :func:`validate`); a machine may be constructed incomplete
    but suite generation requires completeness.
    """

    states: frozenset[StateT]
    initial: StateT
    inputs: frozenset[InputT]
    outputs: frozenset[OutputT]
    transitions: tuple[Transition[StateT, InputT, OutputT], ...]
    _table: Mapping[tuple[StateT, InputT], Transition[StateT, InputT, OutputT]] = (
        field(init=False, repr=False, compare=False)
    )

    def __post_init__(self) -> None:
        if not self.states:
            raise InvalidMachineError("machine has no states")
        if self.initial not in self.states:
            raise InvalidMachineError(
                f"initial state {self.initial!r} is not in the state set"
            )
        if not self.inputs:
            raise InvalidMachineError("machine has an empty input alphabet")
        if not self.outputs:
            raise InvalidMachineError("machine has an empty output alphabet")
        table: dict[tuple[StateT, InputT], Transition[StateT, InputT, OutputT]] = {}
        for tr in self.transitions:
            if tr.source not in self.states:
                raise InvalidMachineError(
                    f"transition source {tr.source!r} is not in the state set"
                )
            if tr.target not in self.states:
                raise InvalidMachineError(
                    f"transition target {tr.target!r} is not in the state set"
                )
            if tr.input not in self.inputs:
                raise InvalidMachineError(
                    f"transition input {tr.input!r} is not in the input alphabet"
                )
            if tr.output not in self.outputs:
                raise InvalidMachineError(
                    f"transition output {tr.output!r} is not in the output alphabet"
                )
            key = (tr.source, tr.input)
            if key in table:
                raise NondeterminismError(
                    f"duplicate transition for (state={tr.source!r}, "
                    f"input={tr.input!r})"
                )
            table[key] = tr
        object.__setattr__(self, "_table", table)

    # -- basic operations -------------------------------------------------

    def transition(
        self, state: StateT, symbol: InputT
    ) -> Transition[StateT, InputT, OutputT] | None:
        """Return the transition for (state, symbol), or None."""
        return self._table.get((state, symbol))

    def step(self, state: StateT, symbol: InputT) -> tuple[StateT, OutputT]:
        """Apply one input; return (next state, output).

        Raises IncompleteMachineError if the transition is undefined.
        """
        tr = self._table.get((state, symbol))
        if tr is None:
            raise IncompleteMachineError(((state, symbol),))
        return (tr.target, tr.output)

    def run(
        self, sequence: Iterable[InputT], start: StateT | None = None
    ) -> tuple[OutputT, ...]:
        """Run an input sequence; return the output sequence."""
        state = self.initial if start is None else start
        out: list[OutputT] = []
        for symbol in sequence:
            state, output = self.step(state, symbol)
            out.append(output)
        return tuple(out)

    def state_after(
        self, sequence: Iterable[InputT], start: StateT | None = None
    ) -> StateT:
        """Return the state reached by an input sequence."""
        state = self.initial if start is None else start
        for symbol in sequence:
            state, _ = self.step(state, symbol)
        return state

    # -- structural queries ------------------------------------------------

    def missing_transitions(self) -> tuple[tuple[StateT, InputT], ...]:
        """All (state, input) pairs without a transition, sorted by
        declaration order of a deterministic traversal."""
        missing: list[tuple[StateT, InputT]] = []
        for state in sorted_symbols(self.states):
            for symbol in sorted_symbols(self.inputs):
                if (state, symbol) not in self._table:
                    missing.append((state, symbol))
        return tuple(missing)

    def is_complete(self) -> bool:
        """True when every (state, input) pair has a transition."""
        return len(self._table) == len(self.states) * len(self.inputs)

    def reachable_states(self) -> frozenset[StateT]:
        """States reachable from the initial state."""
        seen: set[StateT] = {self.initial}
        queue: deque[StateT] = deque([self.initial])
        while queue:
            state = queue.popleft()
            for symbol in self.inputs:
                tr = self._table.get((state, symbol))
                if tr is not None and tr.target not in seen:
                    seen.add(tr.target)
                    queue.append(tr.target)
        return frozenset(seen)

    def unreachable_states(self) -> tuple[StateT, ...]:
        """States not reachable from the initial state."""
        reachable = self.reachable_states()
        return tuple(s for s in sorted_symbols(self.states) if s not in reachable)

    def is_strongly_connected(self) -> bool:
        """True when every state reaches every other state."""
        for start in self.states:
            seen: set[StateT] = {start}
            queue: deque[StateT] = deque([start])
            while queue:
                state = queue.popleft()
                for symbol in self.inputs:
                    tr = self._table.get((state, symbol))
                    if tr is not None and tr.target not in seen:
                        seen.add(tr.target)
                        queue.append(tr.target)
            if seen != set(self.states):
                return False
        return True


def sorted_symbols(values: Iterable[StateT]) -> tuple[StateT, ...]:
    """Deterministic ordering for symbol sets.

    Symbols are only required to be hashable; ordering falls back to
    repr() so results do not depend on hash randomization.
    """
    return tuple(sorted(values, key=repr))


@dataclass(frozen=True)
class MooreTransition(Generic[StateT, InputT]):
    """One Moore transition: in ``source`` on ``input``, move to
    ``target``. The output is a function of the state entered, not
    of the transition."""

    source: StateT
    input: InputT
    target: StateT


@dataclass(frozen=True)
class MooreMachine(Generic[StateT, InputT, OutputT]):
    """A deterministic Moore machine.

    A Moore machine is a tuple (S, s0, Sigma, Gamma, delta, lambda)
    with lambda: S -> Gamma: the output depends only on the current
    state. Under the Moore observation model, an observer sees the
    output of the initial state after reset (the initial output)
    and then the output of each state entered.

    Construction validates structural well-formedness: the initial
    state and every transition endpoint belong to the declared state
    set, every transition input belongs to the declared input
    alphabet, no (state, input) pair has two transitions, and every
    state has exactly one output in the output alphabet.
    Completeness, minimality, and reachability are separate checks
    (see :func:`validate`).

    ``state_outputs`` is a tuple of (state, output) pairs, one per
    state; :class:`MooreMachineBuilder` is the convenient
    construction path.
    """

    states: frozenset[StateT]
    initial: StateT
    inputs: frozenset[InputT]
    outputs: frozenset[OutputT]
    transitions: tuple[MooreTransition[StateT, InputT], ...]
    state_outputs: tuple[tuple[StateT, OutputT], ...]
    _table: Mapping[tuple[StateT, InputT], MooreTransition[StateT, InputT]] = (
        field(init=False, repr=False, compare=False)
    )
    _output_table: Mapping[StateT, OutputT] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not self.states:
            raise InvalidMachineError("machine has no states")
        if self.initial not in self.states:
            raise InvalidMachineError(
                f"initial state {self.initial!r} is not in the state set"
            )
        if not self.inputs:
            raise InvalidMachineError("machine has an empty input alphabet")
        if not self.outputs:
            raise InvalidMachineError("machine has an empty output alphabet")
        output_table: dict[StateT, OutputT] = {}
        for state, output in self.state_outputs:
            if state not in self.states:
                raise InvalidMachineError(
                    f"output declared for state {state!r} outside the state set"
                )
            if output not in self.outputs:
                raise InvalidMachineError(
                    f"output {output!r} of state {state!r} is not in the "
                    "output alphabet"
                )
            if state in output_table:
                raise InvalidMachineError(
                    f"state {state!r} has two declared outputs"
                )
            output_table[state] = output
        for state in sorted_symbols(self.states):
            if state not in output_table:
                raise InvalidMachineError(f"state {state!r} has no output")
        table: dict[tuple[StateT, InputT], MooreTransition[StateT, InputT]] = {}
        for tr in self.transitions:
            if tr.source not in self.states:
                raise InvalidMachineError(
                    f"transition source {tr.source!r} is not in the state set"
                )
            if tr.target not in self.states:
                raise InvalidMachineError(
                    f"transition target {tr.target!r} is not in the state set"
                )
            if tr.input not in self.inputs:
                raise InvalidMachineError(
                    f"transition input {tr.input!r} is not in the input alphabet"
                )
            key = (tr.source, tr.input)
            if key in table:
                raise NondeterminismError(
                    f"duplicate transition for (state={tr.source!r}, "
                    f"input={tr.input!r})"
                )
            table[key] = tr
        object.__setattr__(self, "_table", table)
        object.__setattr__(self, "_output_table", output_table)

    # -- basic operations -------------------------------------------------

    def output_of(self, state: StateT) -> OutputT:
        """The output of a state."""
        return self._output_table[state]

    @property
    def initial_output(self) -> OutputT:
        """The output observed after reset, before any input."""
        return self._output_table[self.initial]

    def transition(
        self, state: StateT, symbol: InputT
    ) -> MooreTransition[StateT, InputT] | None:
        """Return the transition for (state, symbol), or None."""
        return self._table.get((state, symbol))

    def step(self, state: StateT, symbol: InputT) -> tuple[StateT, OutputT]:
        """Apply one input; return (next state, output of next state).

        Raises IncompleteMachineError if the transition is undefined.
        """
        tr = self._table.get((state, symbol))
        if tr is None:
            raise IncompleteMachineError(((state, symbol),))
        return (tr.target, self._output_table[tr.target])

    def run(
        self, sequence: Iterable[InputT], start: StateT | None = None
    ) -> tuple[OutputT, ...]:
        """Per-step outputs for an input sequence: the output of
        each state entered, one per input. This is the behavior of
        the converted Mealy machine (see :meth:`to_mealy`); the
        full Moore observation, including the starting state's
        output, is :meth:`observe`."""
        state = self.initial if start is None else start
        out: list[OutputT] = []
        for symbol in sequence:
            state, output = self.step(state, symbol)
            out.append(output)
        return tuple(out)

    def observe(
        self, sequence: Iterable[InputT], start: StateT | None = None
    ) -> tuple[OutputT, ...]:
        """The Moore observation of an input sequence: the output
        of the starting state followed by the output of each state
        entered. The result has one more element than the input
        sequence."""
        state = self.initial if start is None else start
        return (self._output_table[state], *self.run(sequence, start=state))

    def state_after(
        self, sequence: Iterable[InputT], start: StateT | None = None
    ) -> StateT:
        """Return the state reached by an input sequence."""
        state = self.initial if start is None else start
        for symbol in sequence:
            state, _ = self.step(state, symbol)
        return state

    # -- structural queries ------------------------------------------------

    def missing_transitions(self) -> tuple[tuple[StateT, InputT], ...]:
        """All (state, input) pairs without a transition."""
        missing: list[tuple[StateT, InputT]] = []
        for state in sorted_symbols(self.states):
            for symbol in sorted_symbols(self.inputs):
                if (state, symbol) not in self._table:
                    missing.append((state, symbol))
        return tuple(missing)

    def is_complete(self) -> bool:
        """True when every (state, input) pair has a transition."""
        return len(self._table) == len(self.states) * len(self.inputs)

    def reachable_states(self) -> frozenset[StateT]:
        """States reachable from the initial state."""
        seen: set[StateT] = {self.initial}
        queue: deque[StateT] = deque([self.initial])
        while queue:
            state = queue.popleft()
            for symbol in self.inputs:
                tr = self._table.get((state, symbol))
                if tr is not None and tr.target not in seen:
                    seen.add(tr.target)
                    queue.append(tr.target)
        return frozenset(seen)

    def unreachable_states(self) -> tuple[StateT, ...]:
        """States not reachable from the initial state."""
        reachable = self.reachable_states()
        return tuple(s for s in sorted_symbols(self.states) if s not in reachable)

    def is_strongly_connected(self) -> bool:
        """True when every state reaches every other state."""
        for start in self.states:
            seen: set[StateT] = {start}
            queue: deque[StateT] = deque([start])
            while queue:
                state = queue.popleft()
                for symbol in self.inputs:
                    tr = self._table.get((state, symbol))
                    if tr is not None and tr.target not in seen:
                        seen.add(tr.target)
                        queue.append(tr.target)
            if seen != set(self.states):
                return False
        return True

    # -- conversion ---------------------------------------------------------

    def to_mealy(self) -> MealyMachine[StateT, InputT, OutputT]:
        """The converted Mealy machine: same states and transition
        function, with output function lambda'(s, a) =
        lambda(delta(s, a)).

        The Moore observation of an input sequence x is the pair
        (lambda(s0), lambda'(s0, x)): the initial output followed
        by the converted machine's output sequence. The converted
        machine need not be minimal when this machine is: states
        distinguished only by their own output are equivalent in
        the converted machine.
        """
        return MealyMachine(
            states=self.states,
            initial=self.initial,
            inputs=self.inputs,
            outputs=self.outputs,
            transitions=tuple(
                Transition(
                    source=tr.source,
                    input=tr.input,
                    target=tr.target,
                    output=self._output_table[tr.target],
                )
                for tr in self.transitions
            ),
        )


class MooreMachineBuilder(Generic[StateT, InputT, OutputT]):
    """Incremental builder for Moore machines."""

    def __init__(self, initial: StateT, initial_output: OutputT) -> None:
        self._initial = initial
        self._outputs: dict[StateT, OutputT] = {initial: initial_output}
        self._inputs: set[InputT] = set()
        self._output_alphabet: set[OutputT] = {initial_output}
        self._transitions: list[MooreTransition[StateT, InputT]] = []

    def add_state(
        self, state: StateT, output: OutputT
    ) -> MooreMachineBuilder[StateT, InputT, OutputT]:
        self._outputs[state] = output
        self._output_alphabet.add(output)
        return self

    def add_transition(
        self,
        source: StateT,
        symbol: InputT,
        target: StateT,
    ) -> MooreMachineBuilder[StateT, InputT, OutputT]:
        self._inputs.add(symbol)
        self._transitions.append(
            MooreTransition(source=source, input=symbol, target=target)
        )
        return self

    def build(self) -> MooreMachine[StateT, InputT, OutputT]:
        states: set[StateT] = set(self._outputs)
        for tr in self._transitions:
            states.add(tr.source)
            states.add(tr.target)
        return MooreMachine(
            states=frozenset(states),
            initial=self._initial,
            inputs=frozenset(self._inputs),
            outputs=frozenset(self._output_alphabet),
            transitions=tuple(self._transitions),
            state_outputs=tuple(
                (state, self._outputs[state])
                for state in sorted_symbols(self._outputs)
            ),
        )


@dataclass(frozen=True)
class ValidationReport:
    """Result of :func:`validate`. ``ok`` is True when the machine is
    complete, minimal, and fully reachable."""

    complete: bool
    missing: tuple[tuple[object, object], ...]
    minimal: bool
    equivalent_groups: tuple[tuple[object, ...], ...]
    unreachable: tuple[object, ...]
    strongly_connected: bool

    @property
    def ok(self) -> bool:
        return self.complete and self.minimal and not self.unreachable


def equivalence_partition(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> tuple[frozenset[StateT], ...]:
    """Partition states by behavioral equivalence (Moore refinement).

    Requires a complete machine. Two states share a block exactly
    when no input sequence distinguishes them. For a Moore machine,
    states are equivalent when their outputs agree and their
    converted-Mealy behaviors agree; the partition is the converted
    machine's partition refined by state output.
    """
    if isinstance(machine, MooreMachine):
        return _moore_equivalence_partition(machine)
    return _mealy_equivalence_partition(machine)


def _moore_equivalence_partition(
    machine: MooreMachine[StateT, InputT, OutputT],
) -> tuple[frozenset[StateT], ...]:
    result: list[frozenset[StateT]] = []
    for block in _mealy_equivalence_partition(machine.to_mealy()):
        by_output: dict[OutputT, set[StateT]] = {}
        for state in block:
            by_output.setdefault(machine.output_of(state), set()).add(state)
        result.extend(frozenset(states) for states in by_output.values())
    result.sort(key=lambda b: min(repr(s) for s in b))
    return tuple(result)


def _mealy_equivalence_partition(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> tuple[frozenset[StateT], ...]:
    if not machine.is_complete():
        raise IncompleteMachineError(machine.missing_transitions())
    symbols = sorted_symbols(machine.inputs)
    # Initial partition: output signature over all inputs.
    blocks: dict[tuple[OutputT, ...], set[StateT]] = {}
    for state in machine.states:
        signature = tuple(machine.step(state, a)[1] for a in symbols)
        blocks.setdefault(signature, set()).add(state)
    partition: list[set[StateT]] = list(blocks.values())

    def block_index(state: StateT, part: list[set[StateT]]) -> int:
        for idx, block in enumerate(part):
            if state in block:
                return idx
        raise AssertionError("state missing from partition")  # pragma: no cover

    changed = True
    while changed:
        changed = False
        new_partition: list[set[StateT]] = []
        for block in partition:
            refined: dict[tuple[int, ...], set[StateT]] = {}
            for state in block:
                key = tuple(
                    block_index(machine.step(state, a)[0], partition)
                    for a in symbols
                )
                refined.setdefault(key, set()).add(state)
            if len(refined) > 1:
                changed = True
            new_partition.extend(refined.values())
        partition = new_partition
    result = [frozenset(block) for block in partition]
    result.sort(key=lambda b: min(repr(s) for s in b))
    return tuple(result)


def equivalent_state_groups(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> tuple[tuple[StateT, ...], ...]:
    """Groups of mutually equivalent states with size greater than 1."""
    groups: list[tuple[StateT, ...]] = []
    for block in equivalence_partition(machine):
        if len(block) > 1:
            groups.append(sorted_symbols(block))
    return tuple(groups)


def is_minimal(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> bool:
    """True when no two states are behaviorally equivalent."""
    return len(equivalence_partition(machine)) == len(machine.states)


def validate(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> ValidationReport:
    """Validate completeness, minimality, and reachability."""
    complete = machine.is_complete()
    missing: tuple[tuple[object, object], ...] = tuple(machine.missing_transitions())
    if complete:
        groups: tuple[tuple[object, ...], ...] = tuple(
            equivalent_state_groups(machine)
        )
        minimal = not groups
    else:
        groups = ()
        minimal = False
    return ValidationReport(
        complete=complete,
        missing=missing,
        minimal=minimal,
        equivalent_groups=groups,
        unreachable=tuple(machine.unreachable_states()),
        strongly_connected=machine.is_strongly_connected(),
    )


def require_testable(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> None:
    """Raise unless the machine satisfies the suite-generation
    preconditions: complete, minimal, and fully reachable."""
    if not machine.is_complete():
        raise IncompleteMachineError(machine.missing_transitions())
    unreachable = machine.unreachable_states()
    if unreachable:
        raise UnreachableStateError(tuple(unreachable))
    groups = equivalent_state_groups(machine)
    if groups:
        raise NonMinimalMachineError(tuple(groups))


@overload
def minimize(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> tuple[MealyMachine[StateT, InputT, OutputT], Mapping[StateT, StateT]]: ...


@overload
def minimize(
    machine: MooreMachine[StateT, InputT, OutputT],
) -> tuple[MooreMachine[StateT, InputT, OutputT], Mapping[StateT, StateT]]: ...


def minimize(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> tuple[
    MealyMachine[StateT, InputT, OutputT] | MooreMachine[StateT, InputT, OutputT],
    Mapping[StateT, StateT],
]:
    """Return the quotient machine and the state mapping.

    Each equivalence block is represented by its smallest member
    (by repr order). Requires a complete machine. Equivalent Moore
    states share an output, so the quotient's state outputs are
    well defined.
    """
    if isinstance(machine, MooreMachine):
        return _minimize_moore(machine)
    return _minimize_mealy(machine)


def _minimize_moore(
    machine: MooreMachine[StateT, InputT, OutputT],
) -> tuple[MooreMachine[StateT, InputT, OutputT], Mapping[StateT, StateT]]:
    partition = _moore_equivalence_partition(machine)
    representative: dict[StateT, StateT] = {}
    for block in partition:
        rep = sorted_symbols(block)[0]
        for state in block:
            representative[state] = rep
    transitions: list[MooreTransition[StateT, InputT]] = []
    seen: set[tuple[StateT, InputT]] = set()
    for tr in machine.transitions:
        source = representative[tr.source]
        key = (source, tr.input)
        if key in seen:
            continue
        seen.add(key)
        transitions.append(
            MooreTransition(
                source=source,
                input=tr.input,
                target=representative[tr.target],
            )
        )
    representatives = sorted_symbols(set(representative.values()))
    quotient = MooreMachine(
        states=frozenset(representatives),
        initial=representative[machine.initial],
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=tuple(transitions),
        state_outputs=tuple(
            (rep, machine.output_of(rep)) for rep in representatives
        ),
    )
    return quotient, representative


def _minimize_mealy(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> tuple[MealyMachine[StateT, InputT, OutputT], Mapping[StateT, StateT]]:
    partition = _mealy_equivalence_partition(machine)
    representative: dict[StateT, StateT] = {}
    for block in partition:
        rep = sorted_symbols(block)[0]
        for state in block:
            representative[state] = rep
    transitions: list[Transition[StateT, InputT, OutputT]] = []
    seen: set[tuple[StateT, InputT]] = set()
    for tr in machine.transitions:
        source = representative[tr.source]
        key = (source, tr.input)
        if key in seen:
            continue
        seen.add(key)
        transitions.append(
            Transition(
                source=source,
                input=tr.input,
                target=representative[tr.target],
                output=tr.output,
            )
        )
    quotient = MealyMachine(
        states=frozenset(representative.values()),
        initial=representative[machine.initial],
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=tuple(transitions),
    )
    return quotient, representative


@overload
def prune_unreachable(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> MealyMachine[StateT, InputT, OutputT]: ...


@overload
def prune_unreachable(
    machine: MooreMachine[StateT, InputT, OutputT],
) -> MooreMachine[StateT, InputT, OutputT]: ...


def prune_unreachable(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> MealyMachine[StateT, InputT, OutputT] | MooreMachine[StateT, InputT, OutputT]:
    """Return the machine restricted to reachable states."""
    if isinstance(machine, MooreMachine):
        reachable_moore = machine.reachable_states()
        return MooreMachine(
            states=reachable_moore,
            initial=machine.initial,
            inputs=machine.inputs,
            outputs=machine.outputs,
            transitions=tuple(
                tr
                for tr in machine.transitions
                if tr.source in reachable_moore and tr.target in reachable_moore
            ),
            state_outputs=tuple(
                (state, output)
                for state, output in machine.state_outputs
                if state in reachable_moore
            ),
        )
    reachable = machine.reachable_states()
    transitions = tuple(
        tr
        for tr in machine.transitions
        if tr.source in reachable and tr.target in reachable
    )
    return MealyMachine(
        states=reachable,
        initial=machine.initial,
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=transitions,
    )


@overload
def with_sink_state(
    machine: MealyMachine[StateT, InputT, OutputT],
    sink: StateT,
    sink_output: OutputT,
) -> MealyMachine[StateT, InputT, OutputT]: ...


@overload
def with_sink_state(
    machine: MooreMachine[StateT, InputT, OutputT],
    sink: StateT,
    sink_output: OutputT,
) -> MooreMachine[StateT, InputT, OutputT]: ...


def with_sink_state(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    sink: StateT,
    sink_output: OutputT,
) -> MealyMachine[StateT, InputT, OutputT] | MooreMachine[StateT, InputT, OutputT]:
    """Complete a partial machine with an explicit sink state.

    Every missing transition is routed to ``sink`` emitting
    ``sink_output``; the sink loops to itself on every input. This
    makes partial-specification semantics explicit: unspecified
    behavior is defined as "enter the sink", and conformance suites
    then test exactly that definition. For a Moore machine,
    ``sink_output`` is the sink state's output.
    """
    if isinstance(machine, MooreMachine):
        return _with_sink_state_moore(machine, sink, sink_output)
    return _with_sink_state_mealy(machine, sink, sink_output)


def _with_sink_state_moore(
    machine: MooreMachine[StateT, InputT, OutputT],
    sink: StateT,
    sink_output: OutputT,
) -> MooreMachine[StateT, InputT, OutputT]:
    if sink in machine.states:
        raise InvalidMachineError(f"sink state {sink!r} already exists")
    if sink_output not in machine.outputs:
        raise InvalidMachineError(
            f"sink output {sink_output!r} is not in the output alphabet"
        )
    transitions = list(machine.transitions)
    for state, symbol in machine.missing_transitions():
        transitions.append(
            MooreTransition(source=state, input=symbol, target=sink)
        )
    for symbol in machine.inputs:
        transitions.append(
            MooreTransition(source=sink, input=symbol, target=sink)
        )
    return MooreMachine(
        states=frozenset(machine.states | {sink}),
        initial=machine.initial,
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=tuple(transitions),
        state_outputs=(*machine.state_outputs, (sink, sink_output)),
    )


def _with_sink_state_mealy(
    machine: MealyMachine[StateT, InputT, OutputT],
    sink: StateT,
    sink_output: OutputT,
) -> MealyMachine[StateT, InputT, OutputT]:
    if sink in machine.states:
        raise InvalidMachineError(f"sink state {sink!r} already exists")
    if sink_output not in machine.outputs:
        raise InvalidMachineError(
            f"sink output {sink_output!r} is not in the output alphabet"
        )
    transitions = list(machine.transitions)
    for state, symbol in machine.missing_transitions():
        transitions.append(
            Transition(source=state, input=symbol, target=sink, output=sink_output)
        )
    for symbol in machine.inputs:
        transitions.append(
            Transition(source=sink, input=symbol, target=sink, output=sink_output)
        )
    return MealyMachine(
        states=frozenset(machine.states | {sink}),
        initial=machine.initial,
        inputs=machine.inputs,
        outputs=machine.outputs,
        transitions=tuple(transitions),
    )


def distinguishing_sequence(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    first: StateT,
    second: StateT,
) -> tuple[InputT, ...] | None:
    """Shortest input sequence distinguishing two states, or None
    when the states are equivalent. Requires a complete machine.

    For a Moore machine, states with different outputs are
    distinguished by the empty sequence: their outputs differ
    before any input is applied.
    """
    if isinstance(machine, MooreMachine):
        if first == second:
            return None
        if machine.output_of(first) != machine.output_of(second):
            return ()
        return distinguishing_sequence(machine.to_mealy(), first, second)
    if first == second:
        return None
    symbols = sorted_symbols(machine.inputs)
    # BFS over state pairs.
    start = (first, second)
    visited: set[tuple[StateT, StateT]] = {start}
    queue: deque[tuple[tuple[StateT, StateT], tuple[InputT, ...]]] = deque(
        [(start, ())]
    )
    while queue:
        (p, q), path = queue.popleft()
        for symbol in symbols:
            p_next, p_out = machine.step(p, symbol)
            q_next, q_out = machine.step(q, symbol)
            candidate = (*path, symbol)
            if p_out != q_out:
                return candidate
            pair = (p_next, q_next) if repr(p_next) <= repr(q_next) else (q_next, p_next)
            if p_next != q_next and pair not in visited:
                visited.add(pair)
                queue.append(((p_next, q_next), candidate))
    return None


@overload
def equivalent(
    first: MealyMachine[StateT, InputT, OutputT],
    second: MealyMachine[StateT, InputT, OutputT],
) -> bool: ...


@overload
def equivalent(
    first: MooreMachine[StateT, InputT, OutputT],
    second: MooreMachine[StateT, InputT, OutputT],
) -> bool: ...


def equivalent(
    first: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    second: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
) -> bool:
    """Behavioral equivalence of two complete machines over the same
    alphabets, decided by product-machine exploration.

    Two Moore machines are equivalent when their initial outputs
    agree and their converted Mealy machines are equivalent: the
    Moore observation of every input sequence then agrees.
    """
    if isinstance(first, MooreMachine) and isinstance(second, MooreMachine):
        if first.inputs != second.inputs or first.outputs != second.outputs:
            raise InvalidMachineError("machines have different alphabets")
        if not first.is_complete():
            raise IncompleteMachineError(first.missing_transitions())
        if not second.is_complete():
            raise IncompleteMachineError(second.missing_transitions())
        if first.initial_output != second.initial_output:
            return False
        return equivalent(first.to_mealy(), second.to_mealy())
    if isinstance(first, MooreMachine) or isinstance(second, MooreMachine):
        raise InvalidMachineError(
            "cannot compare a Mealy machine with a Moore machine"
        )
    return _equivalent_mealy(first, second)


def _equivalent_mealy(
    first: MealyMachine[StateT, InputT, OutputT],
    second: MealyMachine[StateT, InputT, OutputT],
) -> bool:
    if first.inputs != second.inputs or first.outputs != second.outputs:
        raise InvalidMachineError("machines have different alphabets")
    if not first.is_complete():
        raise IncompleteMachineError(first.missing_transitions())
    if not second.is_complete():
        raise IncompleteMachineError(second.missing_transitions())
    symbols = sorted_symbols(first.inputs)
    start = (first.initial, second.initial)
    visited: set[tuple[StateT, StateT]] = {start}
    queue: deque[tuple[StateT, StateT]] = deque([start])
    while queue:
        p, q = queue.popleft()
        for symbol in symbols:
            p_next, p_out = first.step(p, symbol)
            q_next, q_out = second.step(q, symbol)
            if p_out != q_out:
                return False
            pair = (p_next, q_next)
            if pair not in visited:
                visited.add(pair)
                queue.append(pair)
    return True


class MachineBuilder(Generic[StateT, InputT, OutputT]):
    """Incremental builder for Mealy machines."""

    def __init__(self, initial: StateT) -> None:
        self._initial = initial
        self._states: set[StateT] = {initial}
        self._inputs: set[InputT] = set()
        self._outputs: set[OutputT] = set()
        self._transitions: list[Transition[StateT, InputT, OutputT]] = []

    def add_state(self, state: StateT) -> MachineBuilder[StateT, InputT, OutputT]:
        self._states.add(state)
        return self

    def add_transition(
        self,
        source: StateT,
        symbol: InputT,
        target: StateT,
        output: OutputT,
    ) -> MachineBuilder[StateT, InputT, OutputT]:
        self._states.add(source)
        self._states.add(target)
        self._inputs.add(symbol)
        self._outputs.add(output)
        self._transitions.append(
            Transition(source=source, input=symbol, target=target, output=output)
        )
        return self

    def build(self) -> MealyMachine[StateT, InputT, OutputT]:
        return MealyMachine(
            states=frozenset(self._states),
            initial=self._initial,
            inputs=frozenset(self._inputs),
            outputs=frozenset(self._outputs),
            transitions=tuple(self._transitions),
        )


def iter_transitions(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Iterator[Transition[StateT, InputT, OutputT]]:
    """Iterate transitions in deterministic (repr) order."""
    yield from sorted(
        machine.transitions,
        key=lambda tr: (repr(tr.source), repr(tr.input)),
    )
