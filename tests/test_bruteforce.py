"""Brute-force completeness cross-checks.

For tiny specifications, enumerate implementations exhaustively (or
sample densely where exhaustive enumeration is infeasible) and
confirm: suite verdict == behavioral equivalence verdict. This is
the empirical counterpart of the k-completeness theorem.
"""

from __future__ import annotations

import random
from itertools import product

from corpus import tiny_three, tiny_two
from mealytest import (
    MachineAdapter,
    MachineBuilder,
    MealyMachine,
    Transition,
    equivalent,
    hsi_method_suite,
    run_suite,
    w_method_suite,
    wp_method_suite,
)


def _enumerate_implementations(
    spec: MealyMachine[str, str, str], n_impl_states: int
) -> list[MealyMachine[int, str, str]]:
    """All complete deterministic implementations with the given
    number of states (initial state 0), over the spec alphabets."""
    inputs = sorted(spec.inputs)
    outputs = sorted(spec.outputs)
    pairs = [(s, a) for s in range(n_impl_states) for a in inputs]
    options = [(t, o) for t in range(n_impl_states) for o in outputs]
    impls: list[MealyMachine[int, str, str]] = []
    for choice in product(options, repeat=len(pairs)):
        transitions = tuple(
            Transition(source=s, input=a, target=t, output=o)
            for (s, a), (t, o) in zip(pairs, choice, strict=True)
        )
        impls.append(
            MealyMachine(
                states=frozenset(range(n_impl_states)),
                initial=0,
                inputs=spec.inputs,
                outputs=spec.outputs,
                transitions=transitions,
            )
        )
    return impls


def _as_int_spec(spec: MealyMachine[str, str, str]) -> MealyMachine[int, str, str]:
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
            for tr in spec.transitions
        ),
    )


def _check_verdicts(
    spec: MealyMachine[str, str, str],
    impls: list[MealyMachine[int, str, str]],
    extra_states: int,
) -> None:
    int_spec = _as_int_spec(spec)
    for suite in (
        w_method_suite(spec, extra_states),
        wp_method_suite(spec, extra_states),
        hsi_method_suite(spec, extra_states),
    ):
        for impl in impls:
            expected = equivalent(int_spec, impl)
            actual = run_suite(suite, MachineAdapter(impl)).passed
            assert actual == expected, (
                f"suite verdict {actual} != equivalence {expected} "
                f"for impl {impl.transitions}"
            )


def test_bruteforce_single_state_k1_exhaustive() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("only")
    builder.add_transition("only", "x", "only", "1")
    builder.add_transition("only", "y", "only", "0")
    spec = builder.build()
    impls = _enumerate_implementations(spec, 1) + _enumerate_implementations(spec, 2)
    assert len(impls) == 4 + 256
    _check_verdicts(spec, impls, extra_states=1)


def test_bruteforce_tiny_two_k1_exhaustive() -> None:
    spec = tiny_two()
    impls = _enumerate_implementations(spec, 2) + _enumerate_implementations(spec, 3)
    assert len(impls) == 256 + 46656
    _check_verdicts(spec, impls, extra_states=1)


def test_bruteforce_tiny_three_k0_exhaustive() -> None:
    spec = tiny_three()
    impls = _enumerate_implementations(spec, 3)
    assert len(impls) == 46656
    _check_verdicts(spec, impls, extra_states=0)


def test_bruteforce_tiny_three_k1_sampled() -> None:
    spec = tiny_three()
    rng = random.Random(20261206)
    inputs = sorted(spec.inputs)
    outputs = sorted(spec.outputs)
    impls: list[MealyMachine[int, str, str]] = []
    for _ in range(3000):
        transitions = tuple(
            Transition(
                source=s,
                input=a,
                target=rng.randrange(4),
                output=rng.choice(outputs),
            )
            for s in range(4)
            for a in inputs
        )
        impls.append(
            MealyMachine(
                states=frozenset(range(4)),
                initial=0,
                inputs=spec.inputs,
                outputs=spec.outputs,
                transitions=transitions,
            )
        )
    _check_verdicts(spec, impls, extra_states=1)
