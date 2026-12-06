"""Regression 002: Wp identifiers were not harmonized.

Bug: partial_characterization_sets computed each W_s independently
(shortest distinguishing sequences per pair, greedy elimination per
state). The resulting family can fail harmonization: distinct
states s and t with no distinguishing sequence in W_s ∩ W_t. The
Wp completeness argument identifies an implementation state
reached by an access sequence as s because it matches s on W_s;
without a shared distinguishing sequence, the same implementation
state can also match t on W_t, so identification is not unique
and the argument breaks.

Witness machine (below): states S and T are distinguished only at
depth 3. The independent construction yields W_S = {aaa} and
W_T = {aab}, whose intersection is empty.

Fix: W_s is the subset of the global characterization set W
consisting of the sequences that distinguish s from at least one
other state (the standard definition). Some sequence of W
distinguishes s from t, and it lies in both W_s and W_t, so the
family is harmonized by construction. HSI identifiers are then
obtained by harmonization-preserving reduction of these sets, so
HSI(s) ⊆ W_s for every state.

Teeth: on the unfixed code, the harmonization assertion fails for
the pair (S, T) of the witness machine.
"""

from __future__ import annotations

from itertools import combinations

from mealytest import (
    MachineBuilder,
    MealyMachine,
    characterization_set,
    harmonized_state_identifiers,
    partial_characterization_sets,
)


def _witness() -> MealyMachine[str, str, int]:
    builder: MachineBuilder[str, str, int] = MachineBuilder("S")
    for state in ("T", "S1", "T1", "S2", "T2", "Z"):
        builder.add_state(state)
    builder.add_transition("S", "a", "S1", 0)
    builder.add_transition("S", "b", "Z", 0)
    builder.add_transition("T", "a", "T1", 0)
    builder.add_transition("T", "b", "Z", 0)
    builder.add_transition("S1", "a", "S2", 0)
    builder.add_transition("S1", "b", "Z", 0)
    builder.add_transition("T1", "a", "T2", 0)
    builder.add_transition("T1", "b", "Z", 0)
    builder.add_transition("S2", "a", "Z", 1)
    builder.add_transition("S2", "b", "Z", 0)
    builder.add_transition("T2", "a", "Z", 0)
    builder.add_transition("T2", "b", "Z", 1)
    builder.add_transition("Z", "a", "Z", 0)
    builder.add_transition("Z", "b", "T", 0)
    return builder.build()


def _distinguishes(
    machine: MealyMachine[str, str, int],
    first: str,
    second: str,
    sequence: tuple[str, ...],
) -> bool:
    return machine.run(sequence, start=first) != machine.run(
        sequence, start=second
    )


def test_partial_sets_are_subsets_of_w_and_harmonized() -> None:
    machine = _witness()
    w_set = characterization_set(machine)
    partial = partial_characterization_sets(machine)
    for state, ids in partial.items():
        assert ids <= w_set, (state, ids)
        assert ids, state
    for first, second in combinations(sorted(partial), 2):
        common = partial[first] & partial[second]
        assert any(
            _distinguishes(machine, first, second, seq) for seq in common
        ), (first, second, partial[first], partial[second])


def test_hsi_identifiers_refine_partial_sets() -> None:
    machine = _witness()
    partial = partial_characterization_sets(machine)
    identifiers = harmonized_state_identifiers(machine)
    for state, ids in identifiers.items():
        assert ids <= partial[state], (state, ids, partial[state])
    for first, second in combinations(sorted(identifiers), 2):
        common = identifiers[first] & identifiers[second]
        assert any(
            _distinguishes(machine, first, second, seq) for seq in common
        ), (first, second)
