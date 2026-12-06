"""Brute-force completeness cross-checks for Moore suites.

The Moore fault domain F_M(k) contains every deterministic
complete implementation observed through the Moore model (initial
output plus per-step outputs) with at most n + k states and a
reliable reset. Such an implementation is exactly a Mealy machine
together with an initial output, so the enumeration below covers
the whole domain, Moore-shaped implementations included.

For tiny specifications, enumerate implementations exhaustively
(or sample densely where exhaustive enumeration is infeasible)
and confirm: suite verdict == Moore equivalence verdict.
"""

from __future__ import annotations

import random
from itertools import product

from corpus import moore_tiny_three, moore_tiny_two, output_only_pair
from mealytest import (
    MealyMachine,
    MooreMachine,
    MooreTransition,
    TestSuite,
    Transition,
    equivalent,
    hsi_method_suite,
    w_method_suite,
    wp_method_suite,
)

# An implementation in the Moore fault domain: a Mealy machine
# (per-step behavior) plus an initial output.
Impl = tuple[MealyMachine[int, str, str], str]


def _enumerate_implementations(
    spec: MooreMachine[str, str, str], n_impl_states: int
) -> list[Impl]:
    inputs = sorted(spec.inputs)
    outputs = sorted(spec.outputs)
    pairs = [(s, a) for s in range(n_impl_states) for a in inputs]
    options = [(t, o) for t in range(n_impl_states) for o in outputs]
    impls: list[Impl] = []
    for choice in product(options, repeat=len(pairs)):
        transitions = tuple(
            Transition(source=s, input=a, target=t, output=o)
            for (s, a), (t, o) in zip(pairs, choice, strict=True)
        )
        machine = MealyMachine(
            states=frozenset(range(n_impl_states)),
            initial=0,
            inputs=spec.inputs,
            outputs=spec.outputs,
            transitions=transitions,
        )
        for initial_output in outputs:
            impls.append((machine, initial_output))
    return impls


def _converted_int_spec(
    spec: MooreMachine[str, str, str],
) -> MealyMachine[int, str, str]:
    converted = spec.to_mealy()
    mapping = {state: idx for idx, state in enumerate(sorted(spec.states))}
    return MealyMachine(
        states=frozenset(mapping.values()),
        initial=mapping[spec.initial],
        inputs=spec.inputs,
        outputs=spec.outputs,
        transitions=tuple(
            Transition(
                source=mapping[tr.source],
                input=tr.input,
                target=mapping[tr.target],
                output=tr.output,
            )
            for tr in converted.transitions
        ),
    )


def _suite_verdict(suite: TestSuite[str, str], impl: Impl) -> bool:
    machine, initial_output = impl
    for case in suite.cases:
        if initial_output != case.initial_expected:
            return False
        if machine.run(case.inputs) != case.expected:
            return False
    return True


def _check_verdicts(
    spec: MooreMachine[str, str, str], impls: list[Impl], extra_states: int
) -> None:
    int_spec = _converted_int_spec(spec)
    for suite in (
        w_method_suite(spec, extra_states),
        wp_method_suite(spec, extra_states),
        hsi_method_suite(spec, extra_states),
    ):
        for impl in impls:
            machine, initial_output = impl
            expected = initial_output == spec.initial_output and equivalent(
                int_spec, machine
            )
            actual = _suite_verdict(suite, impl)
            assert actual == expected, (
                f"suite verdict {actual} != Moore equivalence {expected} "
                f"for impl initial={initial_output!r} "
                f"transitions={machine.transitions}"
            )


def test_moore_bruteforce_single_state_k1_exhaustive() -> None:
    spec = MooreMachine(
        states=frozenset({"only"}),
        initial="only",
        inputs=frozenset({"x", "y"}),
        outputs=frozenset({"0", "1"}),
        transitions=(
            MooreTransition("only", "x", "only"),
            MooreTransition("only", "y", "only"),
        ),
        state_outputs=(("only", "1"),),
    )
    impls = _enumerate_implementations(spec, 1) + _enumerate_implementations(spec, 2)
    assert len(impls) == 8 + 512
    _check_verdicts(spec, impls, extra_states=1)


def test_moore_bruteforce_tiny_two_k1_exhaustive() -> None:
    spec = moore_tiny_two()
    impls = _enumerate_implementations(spec, 2) + _enumerate_implementations(spec, 3)
    assert len(impls) == 512 + 93312
    _check_verdicts(spec, impls, extra_states=1)


def test_moore_bruteforce_tiny_three_k0_exhaustive() -> None:
    spec = moore_tiny_three()
    impls = _enumerate_implementations(spec, 3)
    assert len(impls) == 93312
    _check_verdicts(spec, impls, extra_states=0)


def test_moore_bruteforce_output_only_pair_k0_exhaustive() -> None:
    # The converted machine is not minimal (n' = 1 < n = 2), so
    # the k=0 Moore suite is a k'=1 Mealy suite for the minimized
    # conversion plus the initial-output check.
    spec = output_only_pair()
    impls = _enumerate_implementations(spec, 2)
    assert len(impls) == 512
    _check_verdicts(spec, impls, extra_states=0)


def test_moore_bruteforce_output_only_pair_k1_sampled() -> None:
    spec = output_only_pair()
    rng = random.Random(20261207)
    inputs = sorted(spec.inputs)
    outputs = sorted(spec.outputs)
    impls: list[Impl] = []
    for _ in range(3000):
        transitions = tuple(
            Transition(
                source=s,
                input=a,
                target=rng.randrange(3),
                output=rng.choice(outputs),
            )
            for s in range(3)
            for a in inputs
        )
        impls.append(
            (
                MealyMachine(
                    states=frozenset(range(3)),
                    initial=0,
                    inputs=spec.inputs,
                    outputs=spec.outputs,
                    transitions=transitions,
                ),
                rng.choice(outputs),
            )
        )
    _check_verdicts(spec, impls, extra_states=1)
