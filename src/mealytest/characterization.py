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


def harmonized_state_identifiers(
    machine: MealyMachine[StateT, InputT, OutputT],
) -> Mapping[StateT, frozenset[tuple[InputT, ...]]]:
    """Harmonized state identifiers HSI(s) for the HSI-method.

    The family {HSI(s)} satisfies two properties for every pair of
    distinct states s, t:

    1. HSI(s) distinguishes s from t (some sequence in HSI(s)
       yields different outputs from s and t);
    2. harmonization: HSI(s) and HSI(t) share a sequence that
       distinguishes s from t.

    Property 2 makes state identification unique across identifier
    sets: an implementation state matching s on HSI(s) and t on
    HSI(t) would have to reproduce two different output sequences
    for the shared distinguishing sequence. This is the property
    that lets the HSI-method identify states in a single phase,
    where the Wp-method's partial sets need a separate
    identification phase with the global characterization set
    (Luo, Petrenko, and Bochmann 1994).

    Construction: start from the shortest distinguishing sequence
    for every state pair (the same sequence enters both states'
    identifier sets), then greedily remove sequences while both
    properties above are preserved.
    """
    require_testable(machine)
    states = sorted_symbols(machine.states)
    if len(states) == 1:
        return {states[0]: frozenset({()})}
    pair_sequence: dict[tuple[StateT, StateT], tuple[InputT, ...]] = {}
    identifiers: dict[StateT, set[tuple[InputT, ...]]] = {
        state: set() for state in states
    }
    for first, second in combinations(states, 2):
        seq = distinguishing_sequence(machine, first, second)
        if seq is None:  # pragma: no cover - minimality checked above
            raise AssertionError("minimal machine has equivalent states")
        pair_sequence[(first, second)] = seq
        identifiers[first].add(seq)
        identifiers[second].add(seq)

    def removal_preserves(state: StateT, seq: tuple[InputT, ...]) -> bool:
        rest = identifiers[state] - {seq}
        for other in states:
            if other == state:
                continue
            if not any(
                _distinguishes(machine, state, other, w) for w in rest
            ):
                return False
            common = rest & identifiers[other]
            if not any(
                _distinguishes(machine, state, other, w) for w in common
            ):
                return False
        return True

    for state in states:
        ordered = sorted(
            identifiers[state], key=lambda s: (len(s), tuple(repr(x) for x in s))
        )
        for seq in ordered:
            if seq in identifiers[state] and removal_preserves(state, seq):
                identifiers[state].remove(seq)
    return {state: frozenset(ids) for state, ids in identifiers.items()}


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
