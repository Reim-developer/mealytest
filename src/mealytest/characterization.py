"""Characterization sets, state covers, and distinguishing sequences.

A characterization set W is a set of input sequences such that every
pair of distinct states is distinguished by at least one sequence in
W: applying the sequence from the two states yields different output
sequences. W exists exactly for minimal machines.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from itertools import combinations

from mealytest.model import (
    InputT,
    MealyMachine,
    OutputT,
    StateT,
    sorted_symbols,
    distinguishing_sequence,
    require_testable,
)


def _distinguishes(
    machine: MealyMachine[StateT, InputT, OutputT],
    first: StateT,
    second: StateT,
    sequence: tuple[InputT, ...],
) -> bool:
    return machine.run(sequence, start=first) != machine.run(sequence, start=second)


def characterization_set(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> frozenset[tuple[InputT, ...]]:
    """Compute a characterization set W for a minimal machine.

    Construction: a shortest distinguishing sequence for every state
    pair, followed by greedy redundancy elimination (a sequence is
    dropped when every pair it distinguishes is also distinguished by
    another retained sequence). The result distinguishes every pair.
    """
    require_testable(machine)
    states = sorted_symbols(machine.states)
    pairs = list(combinations(states, 2))
    if not pairs:
        # Single-state machine: the empty sequence is the
        # characterization set; suites then explore the middle
        # sequences, which decide equivalence within F(k).
        return frozenset({()})
    candidates: list[tuple[InputT, ...]] = []
    coverage: dict[tuple[InputT, ...], set[tuple[StateT, StateT]]] = {}
    for first, second in pairs:
        seq = distinguishing_sequence(machine, first, second)
        if seq is None:  # pragma: no cover - minimality checked above
            raise AssertionError("minimal machine has equivalent states")
        if seq not in coverage:
            candidates.append(seq)
            coverage[seq] = set()
        coverage[seq].add((first, second))
    # Extend coverage: a candidate may distinguish pairs beyond the
    # one it was computed for.
    for seq in candidates:
        for first, second in pairs:
            if _distinguishes(machine, first, second, seq):
                coverage[seq].add((first, second))
    # Greedy elimination in deterministic order.
    retained: list[tuple[InputT, ...]] = list(candidates)
    for seq in candidates:
        others = [s for s in retained if s != seq]
        covered: set[tuple[StateT, StateT]] = set()
        for other in others:
            covered |= coverage[other]
        if covered >= coverage[seq]:
            retained = others
    return frozenset(retained)


def partial_characterization_sets(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Mapping[StateT, frozenset[tuple[InputT, ...]]]:
    """Per-state characterization sets W_s for the Wp-method.

    W_s distinguishes state s from every other state. Each W_s is
    reduced greedily like the global characterization set.
    """
    require_testable(machine)
    states = sorted_symbols(machine.states)
    result: dict[StateT, frozenset[tuple[InputT, ...]]] = {}
    for state in states:
        others = [s for s in states if s != state]
        if not others:
            result[state] = frozenset({()})
            continue
        candidates: list[tuple[InputT, ...]] = []
        coverage: dict[tuple[InputT, ...], set[StateT]] = {}
        for other in others:
            seq = distinguishing_sequence(machine, state, other)
            if seq is None:  # pragma: no cover - minimality checked above
                raise AssertionError("minimal machine has equivalent states")
            if seq not in coverage:
                candidates.append(seq)
                coverage[seq] = set()
            coverage[seq].add(other)
        for seq in candidates:
            for other in others:
                if _distinguishes(machine, state, other, seq):
                    coverage[seq].add(other)
        retained: list[tuple[InputT, ...]] = list(candidates)
        for seq in candidates:
            rest = [s for s in retained if s != seq]
            covered: set[StateT] = set()
            for other_seq in rest:
                covered |= coverage[other_seq]
            if covered >= coverage[seq]:
                retained = rest
        result[state] = frozenset(retained)
    return result


def state_cover(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Mapping[StateT, tuple[InputT, ...]]:
    """Shortest access sequence for every state (BFS tree from the
    initial state). The initial state maps to the empty sequence."""
    require_testable(machine)
    symbols = sorted_symbols(machine.inputs)
    cover: dict[StateT, tuple[InputT, ...]] = {machine.initial: ()}
    queue: deque[StateT] = deque([machine.initial])
    while queue:
        state = queue.popleft()
        for symbol in symbols:
            target, _ = machine.step(state, symbol)
            if target not in cover:
                cover[target] = (*cover[state], symbol)
                queue.append(target)
    return cover


def transition_cover(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> frozenset[tuple[InputT, ...]]:
    """State cover extended by one input: reaches every transition."""
    cover = state_cover(machine)
    sequences: set[tuple[InputT, ...]] = set()
    for access in cover.values():
        for symbol in machine.inputs:
            sequences.add((*access, symbol))
    return frozenset(sequences)
