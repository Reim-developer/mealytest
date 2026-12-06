"""EFSM input abstraction: partitions, abstract machines, and
concretized suites.

Data-carrying inputs are handled by abstraction: the user
partitions the concrete input domain into finitely many classes,
models the system's behavior per class as a Mealy machine over
abstract symbols, and mealytest generates a k-complete suite over
the abstract alphabet. Each abstract test case is concretized by
replacing every abstract symbol with a representative concrete
input of its class.

Completeness is relative to the abstraction. The abstraction is
*sound* when the concrete system's behavior is uniform within
each class: for every reachable concrete state and every pair of
concrete inputs in one class, the outputs agree and the successor
states have the same abstract behavior. Under soundness, the
concretized suite is k-complete for the abstract fault domain: a
concrete implementation whose abstraction is sound passes the
concretized suite if and only if its abstraction is equivalent
to the abstract specification. When soundness fails, no such
guarantee holds; :func:`check_abstraction` probes soundness by
sampling several representatives per class and comparing their
observed behavior. The probe is sampling evidence, not a proof.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar, cast, overload

from mealytest.characterization import characterization_set, transition_cover
from mealytest.errors import InvalidMachineError
from mealytest.model import (
    InputT,
    MealyMachine,
    MooreMachine,
    OutputT,
    StateT,
    Transition,
    sorted_symbols,
    equivalent,
)
from mealytest.mutants import KillReport, Mutant
from mealytest.suites import (
    Adapter,
    MachineAdapter,
    TestCase,
    TestSuite,
    suite_by_method,
    run_suite,
)

AbstractT = TypeVar("AbstractT", bound=Hashable)
ConcreteT = TypeVar("ConcreteT", bound=Hashable)


@dataclass(frozen=True)
class InputClass(Generic[AbstractT, ConcreteT]):
    """One abstract input class: an abstract symbol and the
    concrete representatives sampled from its class. The first
    representative is canonical: concretization uses it."""

    symbol: AbstractT
    representatives: tuple[ConcreteT, ...]

    def __post_init__(self) -> None:
        if not self.representatives:
            raise InvalidMachineError(
                f"input class {self.symbol!r} has no representatives"
            )

    @property
    def representative(self) -> ConcreteT:
        """The canonical representative used for concretization."""
        return self.representatives[0]


@dataclass(frozen=True)
class InputPartition(Generic[AbstractT, ConcreteT]):
    """A finite partition of the concrete input domain into
    abstract classes, represented by sampled representatives.

    Construction validates: at least one class, distinct abstract
    symbols, and pairwise disjoint representative sets (a concrete
    representative belongs to at most one class).
    """

    classes: tuple[InputClass[AbstractT, ConcreteT], ...]
    _by_symbol: Mapping[AbstractT, InputClass[AbstractT, ConcreteT]] = field(
        init=False, repr=False, compare=False
    )
    _class_of: Mapping[ConcreteT, AbstractT] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not self.classes:
            raise InvalidMachineError("input partition has no classes")
        by_symbol: dict[AbstractT, InputClass[AbstractT, ConcreteT]] = {}
        class_of: dict[ConcreteT, AbstractT] = {}
        for cls in self.classes:
            if cls.symbol in by_symbol:
                raise InvalidMachineError(
                    f"duplicate abstract symbol {cls.symbol!r} in partition"
                )
            by_symbol[cls.symbol] = cls
            for rep in cls.representatives:
                if rep in class_of:
                    raise InvalidMachineError(
                        f"representative {rep!r} belongs to both "
                        f"{class_of[rep]!r} and {cls.symbol!r}"
                    )
                class_of[rep] = cls.symbol
        object.__setattr__(self, "_by_symbol", by_symbol)
        object.__setattr__(self, "_class_of", class_of)

    def symbols(self) -> frozenset[AbstractT]:
        """The abstract input alphabet."""
        return frozenset(self._by_symbol)

    def _class(self, symbol: AbstractT) -> InputClass[AbstractT, ConcreteT]:
        cls = self._by_symbol.get(symbol)
        if cls is None:
            raise InvalidMachineError(f"unknown abstract symbol {symbol!r}")
        return cls

    def representative(self, symbol: AbstractT) -> ConcreteT:
        """The canonical representative of a class."""
        return self._class(symbol).representative

    def representatives(self, symbol: AbstractT) -> tuple[ConcreteT, ...]:
        """All sampled representatives of a class."""
        return self._class(symbol).representatives

    def concretize(
        self, sequence: Iterable[AbstractT]
    ) -> tuple[ConcreteT, ...]:
        """Replace each abstract symbol by its canonical
        representative."""
        return tuple(self.representative(symbol) for symbol in sequence)

    def classify(self, concrete: ConcreteT) -> AbstractT | None:
        """The class of a concrete input, by representative
        membership; None when the input is not a representative of
        any class."""
        return self._class_of.get(concrete)


@dataclass(frozen=True)
class EfsmSpec(Generic[StateT, AbstractT, ConcreteT, OutputT]):
    """An EFSM specification: an abstract Mealy machine over the
    symbols of an input partition.

    ``classifier`` optionally maps arbitrary concrete inputs to
    abstract symbols (for building adapters); without it,
    classification is by representative membership.
    """

    partition: InputPartition[AbstractT, ConcreteT]
    machine: MealyMachine[StateT, AbstractT, OutputT]
    classifier: Callable[[ConcreteT], AbstractT] | None = field(
        default=None, compare=False
    )

    def __post_init__(self) -> None:
        symbols = self.partition.symbols()
        if self.machine.inputs != symbols:
            extra = sorted_symbols(self.machine.inputs - symbols)
            missing = sorted_symbols(symbols - self.machine.inputs)
            raise InvalidMachineError(
                "abstract machine inputs do not match the partition: "
                f"not in partition: {extra!r}; not in machine: {missing!r}"
            )

    def classify(self, concrete: ConcreteT) -> AbstractT:
        """The abstract symbol of a concrete input."""
        if self.classifier is not None:
            symbol = self.classifier(concrete)
            if symbol not in self.partition.symbols():
                raise InvalidMachineError(
                    f"classifier mapped {concrete!r} to unknown abstract "
                    f"symbol {symbol!r}"
                )
            return symbol
        symbol = self.partition.classify(concrete)
        if symbol is None:
            raise InvalidMachineError(
                f"concrete input {concrete!r} is not a representative "
                "of any class; supply a classifier for arbitrary "
                "concrete inputs"
            )
        return symbol

    def concretize_case(
        self, case: TestCase[AbstractT, OutputT]
    ) -> TestCase[ConcreteT, OutputT]:
        """Concretize one abstract test case."""
        return TestCase(
            inputs=self.partition.concretize(case.inputs),
            expected=case.expected,
        )

    def wrap_adapter(
        self, inner: Adapter[AbstractT, OutputT]
    ) -> Adapter[ConcreteT, OutputT]:
        """Adapt an abstract adapter to concrete inputs by
        classifying each concrete input before stepping."""
        return _AbstractingAdapter(self, inner)


class _AbstractingAdapter(Generic[StateT, AbstractT, ConcreteT, OutputT]):
    def __init__(
        self,
        spec: EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
        inner: Adapter[AbstractT, OutputT],
    ) -> None:
        self._spec = spec
        self._inner = inner

    def reset(self) -> None:
        self._inner.reset()

    def step(self, symbol: ConcreteT) -> OutputT:
        return self._inner.step(self._spec.classify(symbol))


class EfsmBuilder(Generic[StateT, AbstractT, ConcreteT, OutputT]):
    """Incremental builder for EFSM specifications."""

    def __init__(
        self,
        initial: StateT,
        partition: InputPartition[AbstractT, ConcreteT],
    ) -> None:
        self._initial = initial
        self._partition = partition
        self._states: set[StateT] = {initial}
        self._outputs: set[OutputT] = set()
        self._transitions: list[Transition[StateT, AbstractT, OutputT]] = []
        self._classifier: Callable[[ConcreteT], AbstractT] | None = None

    def add_state(
        self, state: StateT
    ) -> EfsmBuilder[StateT, AbstractT, ConcreteT, OutputT]:
        self._states.add(state)
        return self

    def add_transition(
        self,
        source: StateT,
        symbol: AbstractT,
        target: StateT,
        output: OutputT,
    ) -> EfsmBuilder[StateT, AbstractT, ConcreteT, OutputT]:
        self._states.add(source)
        self._states.add(target)
        self._outputs.add(output)
        self._transitions.append(
            Transition(source=source, input=symbol, target=target, output=output)
        )
        return self

    def with_classifier(
        self, classifier: Callable[[ConcreteT], AbstractT]
    ) -> EfsmBuilder[StateT, AbstractT, ConcreteT, OutputT]:
        self._classifier = classifier
        return self

    def build(self) -> EfsmSpec[StateT, AbstractT, ConcreteT, OutputT]:
        machine = MealyMachine(
            states=frozenset(self._states),
            initial=self._initial,
            inputs=self._partition.symbols(),
            outputs=frozenset(self._outputs),
            transitions=tuple(self._transitions),
        )
        return EfsmSpec(
            partition=self._partition,
            machine=machine,
            classifier=self._classifier,
        )


def efsm_suite(
    spec: EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
    extra_states: int = 0,
    method: str = "wp",
    *,
    prune_prefixes: bool = True,
) -> TestSuite[ConcreteT, OutputT]:
    """Generate a k-complete abstract suite and concretize it.

    The abstract suite is k-complete for the abstract machine;
    concretization replaces each abstract symbol by its class's
    canonical representative. Completeness for concrete
    implementations holds under the soundness precondition (see
    the module docstring).
    """
    abstract = suite_by_method(
        spec.machine, method, extra_states, prune_prefixes
    )
    cases = tuple(spec.concretize_case(case) for case in abstract.cases)
    return TestSuite(
        cases=cases,
        method=abstract.method,
        extra_states=extra_states,
        spec_kind="efsm",
    )


@overload
def suite_for(
    spec: MealyMachine[StateT, InputT, OutputT],
    method: str = "wp",
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT]: ...


@overload
def suite_for(
    spec: MooreMachine[StateT, InputT, OutputT],
    method: str = "wp",
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT]: ...


@overload
def suite_for(
    spec: EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
    method: str = "wp",
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[ConcreteT, OutputT]: ...


def suite_for(
    spec: MealyMachine[StateT, InputT, OutputT]
    | MooreMachine[StateT, InputT, OutputT]
    | EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
    method: str = "wp",
    extra_states: int = 0,
    *,
    prune_prefixes: bool = True,
) -> TestSuite[InputT, OutputT] | TestSuite[ConcreteT, OutputT]:
    """Generate a suite for any specification kind by method name
    ("w", "wp", or "hsi")."""
    if isinstance(spec, EfsmSpec):
        return efsm_suite(
            spec, extra_states, method, prune_prefixes=prune_prefixes
        )
    return suite_by_method(spec, method, extra_states, prune_prefixes)


@dataclass(frozen=True)
class AbstractionViolation(Generic[AbstractT, ConcreteT, OutputT]):
    """Two representatives of one class behaved differently.

    After the concrete ``prefix`` (the canonical concretization of
    an abstract access sequence), applying ``representative``
    instead of ``canonical`` produced different outputs over the
    probed step and the distinguishing ``suffix``.
    """

    symbol: AbstractT
    prefix: tuple[ConcreteT, ...]
    canonical: ConcreteT
    representative: ConcreteT
    suffix: tuple[AbstractT, ...]
    canonical_outputs: tuple[OutputT, ...]
    representative_outputs: tuple[OutputT, ...]


@dataclass(frozen=True)
class AbstractionReport(Generic[AbstractT, ConcreteT, OutputT]):
    """Result of :func:`check_abstraction`.

    ``probed`` lists classes with at least two sampled
    representatives; ``unprobed`` lists single-representative
    classes, for which uniformity cannot be sampled.
    ``uniform`` is True when no violation was observed among the
    probed classes. It is sampling evidence, not a proof of
    soundness.
    """

    violations: tuple[AbstractionViolation[AbstractT, ConcreteT, OutputT], ...]
    probed: tuple[AbstractT, ...]
    unprobed: tuple[AbstractT, ...]

    @property
    def uniform(self) -> bool:
        return not self.violations


def check_abstraction(
    spec: EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
    adapter: Adapter[ConcreteT, OutputT],
    *,
    samples: Mapping[AbstractT, Sequence[ConcreteT]] | None = None,
) -> AbstractionReport[AbstractT, ConcreteT, OutputT]:
    """Probe abstraction soundness by sampling representatives.

    For every transition-cover prefix of the abstract machine
    (concretized canonically) and every class with at least two
    sampled representatives, the probe applies each
    representative and then every characterization-set suffix,
    comparing the observed outputs against the canonical
    representative's. A mismatch is a non-uniformity: the class
    does not behave as one abstract input in that context, so
    the soundness precondition fails there.

    ``samples`` adds further representatives per class for
    probing. Classes with a single sampled representative are
    reported as unprobed.
    """
    partition = spec.partition
    representatives: dict[AbstractT, list[ConcreteT]] = {
        symbol: list(partition.representatives(symbol))
        for symbol in partition.symbols()
    }
    if samples is not None:
        for symbol, extra in samples.items():
            if symbol not in representatives:
                raise InvalidMachineError(
                    f"samples for unknown abstract symbol {symbol!r}"
                )
            for rep in extra:
                if rep not in representatives[symbol]:
                    representatives[symbol].append(rep)
    probed: list[AbstractT] = []
    unprobed: list[AbstractT] = []
    for symbol in sorted_symbols(partition.symbols()):
        if len(representatives[symbol]) >= 2:
            probed.append(symbol)
        else:
            unprobed.append(symbol)

    prefixes = sorted(
        transition_cover(spec.machine),
        key=lambda s: (len(s), tuple(repr(x) for x in s)),
    )
    suffixes = sorted(
        characterization_set(spec.machine),
        key=lambda s: (len(s), tuple(repr(x) for x in s)),
    )

    def observe(
        prefix: tuple[ConcreteT, ...],
        representative: ConcreteT,
        suffix: tuple[ConcreteT, ...],
    ) -> tuple[OutputT, ...]:
        adapter.reset()
        for symbol in prefix:
            adapter.step(symbol)
        outputs = [adapter.step(representative)]
        for symbol in suffix:
            outputs.append(adapter.step(symbol))
        return tuple(outputs)

    violations: list[AbstractionViolation[AbstractT, ConcreteT, OutputT]] = []
    for symbol in probed:
        reps = representatives[symbol]
        canonical = reps[0]
        for prefix_abstract in prefixes:
            prefix = partition.concretize(prefix_abstract)
            for suffix_abstract in suffixes:
                suffix = partition.concretize(suffix_abstract)
                canonical_outputs = observe(prefix, canonical, suffix)
                for rep in reps[1:]:
                    rep_outputs = observe(prefix, rep, suffix)
                    if rep_outputs != canonical_outputs:
                        violations.append(
                            AbstractionViolation(
                                symbol=symbol,
                                prefix=prefix,
                                canonical=canonical,
                                representative=rep,
                                suffix=suffix_abstract,
                                canonical_outputs=canonical_outputs,
                                representative_outputs=rep_outputs,
                            )
                        )
    return AbstractionReport(
        violations=tuple(violations),
        probed=tuple(probed),
        unprobed=tuple(unprobed),
    )


class _ObjectMachineAdapter(Generic[AbstractT, OutputT]):
    """Adapter bridge for abstract mutant machines (object-typed
    symbols), mirroring the mutant engine's cast boundary."""

    def __init__(self, machine: MealyMachine[object, object, object]) -> None:
        self._inner = MachineAdapter(machine)

    def reset(self) -> None:
        self._inner.reset()

    def step(self, symbol: AbstractT) -> OutputT:
        return cast("OutputT", self._inner.step(cast("object", symbol)))


def evaluate_efsm_kill(
    spec: EfsmSpec[StateT, AbstractT, ConcreteT, OutputT],
    suite: TestSuite[ConcreteT, OutputT],
    mutants: Sequence[Mutant],
) -> KillReport:
    """Kill-rate evaluation for an EFSM specification.

    ``mutants`` are mutants of the abstract machine (from
    ``generate_mutants(spec.machine, ...)``). Each mutant is
    executed through the concretized suite via a classifying
    adapter, so the verdict is the concrete verdict under the
    abstraction. Mutants equivalent to the abstract specification
    are excluded from the denominator.
    """
    spec_as_object: MealyMachine[object, object, object] = MealyMachine(
        states=frozenset(spec.machine.states),
        initial=spec.machine.initial,
        inputs=frozenset(spec.machine.inputs),
        outputs=frozenset(spec.machine.outputs),
        transitions=tuple(
            Transition(
                source=tr.source, input=tr.input, target=tr.target, output=tr.output
            )
            for tr in spec.machine.transitions
        ),
    )
    killed = 0
    equivalent_count = 0
    survivors: list[Mutant] = []
    for mutant in mutants:
        if equivalent(spec_as_object, mutant.machine):
            equivalent_count += 1
            continue
        adapter = spec.wrap_adapter(_ObjectMachineAdapter(mutant.machine))
        result = run_suite(suite, adapter)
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
