"""Test suites: W-, Wp-, and HSI-method generation, and execution.

A test case is an input sequence applied after a reset, with the
expected output sequence computed from the specification. A suite
passes an implementation when every test case reproduces the expected
outputs.

Fault model: implementations are complete deterministic Mealy
machines over the specification alphabets with at most n + k states
(n = specification state count), with a reliable reset to the
initial state. Under this fault model, the W-method suite
P . Sigma^<=(k+1) . W is k-complete: an implementation passes it if
and only if it is behaviorally equivalent to the specification
(Vasilevskii 1973; Chow 1978). The Wp-method replaces W by the
per-state set W_s of the state the prefix reaches in the
specification, preserving completeness with smaller suites
(Fujiwara et al. 1991). The HSI-method replaces W by harmonized
state identifiers HSI(s): identifier sets that pairwise share a
distinguishing sequence, which makes state identification unique
across identifier sets and preserves k-completeness in a single
phase (Luo, Petrenko, and Bochmann 1994).

Moore specifications: the Moore observation of an input sequence
x is the pair (lambda(s0), lambda'(s0, x)) of the initial output
and the converted Mealy machine's output sequence. An
implementation observed through the Moore model (initial output
plus per-step outputs) is therefore a Mealy machine together with
an initial output, with the same state count. The Moore suite is
the initial-output check (attached to every case) together with a
k'-complete Mealy suite for the minimized converted machine,
where k' = k + n - n' (n' = minimized state count): an
implementation with at most n + k states passes it if and only if
its initial output matches and its Mealy behavior is equivalent
to the converted specification, which is Moore conformance. The
minimization step is load-bearing: the converted machine of a
minimal Moore machine need not be minimal, because states
distinguished only by their own output are equivalent after
conversion.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Generic, Protocol, TypeVar, cast, runtime_checkable

from mealytest.characterization import (
    characterization_set,
    harmonized_state_identifiers,
    partial_characterization_sets,
    state_cover,
)
from mealytest.model import (
    InputT,
    MealyMachine,
    MooreMachine,
    OutputT,
    StateT,
    minimize,
    require_testable,
    sorted_symbols,
)

InT = TypeVar("InT", contravariant=True)
OutT = TypeVar("OutT", covariant=True)


@dataclass(frozen=True)
class TestCase(Generic[InputT, OutputT]):
    """One reset-based test case.

    ``initial_expected`` is the expected initial output under the
    Moore observation model: the output observed after reset,
    before any input. It is None for Mealy cases, which perform
    no initial-output check.
    """

    __test__ = False

    inputs: tuple[InputT, ...]
    expected: tuple[OutputT, ...]
    initial_expected: OutputT | None = None


@dataclass(frozen=True)
class TestSuite(Generic[InputT, OutputT]):
    """An ordered, deduplicated set of test cases."""

    __test__ = False

    cases: tuple[TestCase[InputT, OutputT], ...]
    method: str
    extra_states: int
    spec_kind: str = "mealy"

    def __len__(self) -> int:
        return len(self.cases)

    @property
    def total_steps(self) -> int:
        """Total input symbols across all test cases."""
        return sum(len(case.inputs) for case in self.cases)

    def input_sequences(self) -> tuple[tuple[InputT, ...], ...]:
        return tuple(case.inputs for case in self.cases)


@runtime_checkable
class Adapter(Protocol[InT, OutT]):
    """A black-box implementation under test.

    ``reset`` returns the implementation to its initial state;
    ``step`` applies one input symbol and returns the output symbol.
    """

    def reset(self) -> None: ...

    def step(self, symbol: InT) -> OutT: ...


@runtime_checkable
class MooreAdapter(Protocol[InT, OutT]):
    """A black-box implementation under the Moore observation model.

    In addition to ``reset`` and ``step``, ``initial_output``
    returns the output observed after reset, before any input.
    Suites generated from Moore specifications require this method;
    Mealy suites never call it.
    """

    def reset(self) -> None: ...

    def initial_output(self) -> OutT: ...

    def step(self, symbol: InT) -> OutT: ...


@dataclass(frozen=True)
class CaseResult(Generic[InputT, OutputT]):
    """Outcome of one test case.

    ``first_mismatch`` is the index of the first divergent step,
    -1 when the initial output diverged (Moore cases), or None
    when the case passed. ``initial_actual`` is the observed
    initial output, or None when the case performs no
    initial-output check.
    """

    case: TestCase[InputT, OutputT]
    passed: bool
    actual: tuple[OutputT, ...]
    first_mismatch: int | None
    initial_actual: OutputT | None = None


@dataclass(frozen=True)
class SuiteResult(Generic[InputT, OutputT]):
    """Outcome of a suite run."""

    results: tuple[CaseResult[InputT, OutputT], ...]

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def failures(self) -> tuple[CaseResult[InputT, OutputT], ...]:
        return tuple(r for r in self.results if not r.passed)


class MachineAdapter(Generic[StateT, InputT, OutputT]):
    """Adapter wrapping a MealyMachine as the implementation."""

    def __init__(self, machine: MealyMachine[StateT, InputT, OutputT]) -> None:
        self._machine = machine
        self._state = machine.initial

    def reset(self) -> None:
        self._state = self._machine.initial

    def step(self, symbol: InputT) -> OutputT:
        self._state, output = self._machine.step(self._state, symbol)
        return output


class MooreMachineAdapter(Generic[StateT, InputT, OutputT]):
    """Adapter wrapping a MooreMachine as the implementation,
    observed through the Moore model."""

    def __init__(self, machine: MooreMachine[StateT, InputT, OutputT]) -> None:
        self._machine = machine
        self._state = machine.initial

    def reset(self) -> None:
        self._state = self._machine.initial

    def initial_output(self) -> OutputT:
        return self._machine.output_of(self._state)

    def step(self, symbol: InputT) -> OutputT:
        self._state, output = self._machine.step(self._state, symbol)
        return output


def _initial_output_fn(
    adapter: Adapter[InputT, OutputT],
) -> Callable[[], OutputT]:
    fn = cast(
        "Callable[[], OutputT] | None",
        getattr(adapter, "initial_output", None),
    )
    if not callable(fn):
        raise TypeError(
            "test case requires an initial-output check (Moore "
            "specification) but the adapter does not provide "
            "initial_output(); use a Moore adapter"
        )
    return fn


def run_suite(
    suite: TestSuite[InputT, OutputT],
    adapter: Adapter[InputT, OutputT],
) -> SuiteResult[InputT, OutputT]:
    """Run a suite against an adapter, checking outputs per step.

    Cases with an ``initial_expected`` (Moore suites) first check
    the adapter's ``initial_output()`` after reset; an initial
    divergence is reported with ``first_mismatch == -1``. Steps
    are still executed so the full actual output sequence is
    available for diagnosis.
    """
    results: list[CaseResult[InputT, OutputT]] = []
    for case in suite.cases:
        adapter.reset()
        initial_actual: OutputT | None = None
        mismatch: int | None = None
        if case.initial_expected is not None:
            initial_actual = _initial_output_fn(adapter)()
            if initial_actual != case.initial_expected:
                mismatch = -1
        actual: list[OutputT] = []
        for index, symbol in enumerate(case.inputs):
            output = adapter.step(symbol)
            actual.append(output)
            if mismatch is None and output != case.expected[index]:
                mismatch = index
        results.append(
            CaseResult(
                case=case,
                passed=mismatch is None,
                actual=tuple(actual),
                first_mismatch=mismatch,
                initial_actual=initial_actual,
            )
        )
    return SuiteResult(results=tuple(results))


def _middle_sequences(
    symbols: Sequence[InputT], max_length: int
) -> list[tuple[InputT, ...]]:
    sequences: list[tuple[InputT, ...]] = [()]
    for length in range(1, max_length + 1):
        for combo in product(symbols, repeat=length):
            sequences.append(tuple(combo))
    return sequences


def _build_suite(
    machine: MealyMachine[StateT, InputT, OutputT],
    input_sequences: Iterable[tuple[InputT, ...]],
    method: str,
    extra_states: int,
    prune_prefixes: bool,
) -> TestSuite[InputT, OutputT]:
    unique: dict[tuple[InputT, ...], None] = {}
    for seq in input_sequences:
        unique.setdefault(seq, None)
    sequences = list(unique)
    if prune_prefixes:
        sequences = _prune_prefixes(sequences)
    sequences.sort(key=lambda s: (len(s), tuple(repr(x) for x in s)))
    cases = tuple(
        TestCase(inputs=seq, expected=machine.run(seq)) for seq in sequences
    )
    return TestSuite(cases=cases, method=method, extra_states=extra_states)


def _prune_prefixes(
    sequences: list[tuple[InputT, ...]],
) -> list[tuple[InputT, ...]]:
    """Drop sequences that are a proper prefix of another sequence.

    Sound because the runner compares outputs at every step: a fault
    detected by a prefix is detected by every extension of it.
    """
    sequence_set = set(sequences)
    kept: list[tuple[InputT, ...]] = []
    for seq in sequences:
        subsumed = False
        for other in sequence_set:
            if len(other) > len(seq) and other[: len(seq)] == seq:
                subsumed = True
                break
        if not subsumed:
            kept.append(seq)
    return kept


def _moore_suite(
    machine: MooreMachine[StateT, InputT, OutputT],
    method: str,
    extra_states: int,
    prune_prefixes: bool,
) -> TestSuite[InputT, OutputT]:
    """Moore suite: initial-output check on every case plus a
    k'-complete Mealy suite for the minimized converted machine,
    k' = k + n - n'. See the module docstring for the argument."""
    require_testable(machine)
    minimized, _ = minimize(machine.to_mealy())
    adjusted = extra_states + (len(machine.states) - len(minimized.states))
    base = suite_by_method(minimized, method, adjusted, prune_prefixes)
    initial_expected = machine.initial_output
    cases = tuple(
        TestCase(
            inputs=case.inputs,
            expected=case.expected,
            initial_expected=initial_expected,
        )
        for case in base.cases
    )
    return TestSuite(
        cases=cases,
        method=base.method,
        extra_states=extra_states,
        spec_kind="moore",
    )


def suite_by_method(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    method: str,
    extra_states: int,
    prune_prefixes: bool,
) -> TestSuite[InputT, OutputT]:
    if method == "w":
        return w_method_suite(machine, extra_states, prune_prefixes=prune_prefixes)
    if method == "wp":
        return wp_method_suite(machine, extra_states, prune_prefixes=prune_prefixes)
    if method == "hsi":
        return hsi_method_suite(machine, extra_states, prune_prefixes=prune_prefixes)
    raise ValueError(f"unknown suite method {method!r}; expected 'w', 'wp', or 'hsi'")


def w_method_suite(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT]:
    """Generate the W-method suite P . Sigma^<=(k+1) . W.

    ``extra_states`` is k, the maximum number of states the
    implementation may have beyond the specification's state count.
    For a Moore specification, every case additionally checks the
    initial output (see the module docstring).
    """
    if extra_states < 0:
        raise ValueError("extra_states must be non-negative")
    if isinstance(machine, MooreMachine):
        return _moore_suite(machine, "w", extra_states, prune_prefixes)
    cover = state_cover(machine)
    w_set = characterization_set(machine)
    symbols = sorted_symbols(machine.inputs)
    middles = _middle_sequences(symbols, extra_states + 1)
    sequences: list[tuple[InputT, ...]] = []
    for access in cover.values():
        for middle in middles:
            for suffix in w_set:
                sequences.append((*access, *middle, *suffix))
    return _build_suite(machine, sequences, "W", extra_states, prune_prefixes)


def wp_method_suite(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT]:
    """Generate the Wp-method suite.

    For each prefix alpha.beta (alpha in the state cover, beta of
    length at most k+1), the suffix ranges over W_s, the partial
    characterization set of the state s that the prefix reaches in
    the specification. For a Moore specification, every case
    additionally checks the initial output.
    """
    if extra_states < 0:
        raise ValueError("extra_states must be non-negative")
    if isinstance(machine, MooreMachine):
        return _moore_suite(machine, "wp", extra_states, prune_prefixes)
    cover = state_cover(machine)
    partial = partial_characterization_sets(machine)
    symbols = sorted_symbols(machine.inputs)
    middles = _middle_sequences(symbols, extra_states + 1)
    sequences: list[tuple[InputT, ...]] = []
    for access in cover.values():
        for middle in middles:
            reached = machine.state_after((*access, *middle))
            for suffix in partial[reached]:
                sequences.append((*access, *middle, *suffix))
    return _build_suite(machine, sequences, "Wp", extra_states, prune_prefixes)


def hsi_method_suite(
    machine: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT],
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT]:
    """Generate the HSI-method suite.

    For each prefix alpha.beta (alpha in the state cover, beta of
    length at most k+1), the suffix ranges over HSI(s), the
    harmonized identifier set of the state s that the prefix
    reaches in the specification. Harmonization (every pair of
    identifier sets shares a distinguishing sequence) makes state
    identification unique across identifier sets, so the suite is
    k-complete in a single phase (Luo, Petrenko, and Bochmann
    1994). For a Moore specification, every case additionally
    checks the initial output.
    """
    if extra_states < 0:
        raise ValueError("extra_states must be non-negative")
    if isinstance(machine, MooreMachine):
        return _moore_suite(machine, "hsi", extra_states, prune_prefixes)
    cover = state_cover(machine)
    identifiers = harmonized_state_identifiers(machine)
    symbols = sorted_symbols(machine.inputs)
    middles = _middle_sequences(symbols, extra_states + 1)
    sequences: list[tuple[InputT, ...]] = []
    for access in cover.values():
        for middle in middles:
            reached = machine.state_after((*access, *middle))
            for suffix in identifiers[reached]:
                sequences.append((*access, *middle, *suffix))
    return _build_suite(machine, sequences, "HSI", extra_states, prune_prefixes)
