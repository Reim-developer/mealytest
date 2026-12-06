"""Characterization sets, covers, suites, and mutant kill tests."""

from __future__ import annotations

from itertools import combinations

from corpus import corpus_machines, pin_lock, protocol_machine, random_machine
from mealytest import (
    MachineAdapter,
    MealyMachine,
    characterization_set,
    evaluate_kill,
    generate_mutants,
    harmonized_state_identifiers,
    hsi_method_suite,
    partial_characterization_sets,
    run_suite,
    state_cover,
    transition_cover,
    w_method_suite,
    wp_method_suite,
)


def _distinguishes(
    machine: MealyMachine[str, str, str],
    first: str,
    second: str,
    sequence: tuple[str, ...],
) -> bool:
    return machine.run(sequence, start=first) != machine.run(sequence, start=second)


def test_characterization_set_distinguishes_all_pairs() -> None:
    for machine in corpus_machines():
        w_set = characterization_set(machine)
        assert w_set
        for first, second in combinations(sorted(machine.states), 2):
            assert any(
                _distinguishes(machine, first, second, seq) for seq in w_set
            ), f"{first} vs {second} not distinguished"


def test_partial_sets_distinguish_their_state() -> None:
    for machine in corpus_machines():
        partial = partial_characterization_sets(machine)
        for state, w_s in partial.items():
            for other in machine.states:
                if other == state:
                    continue
                assert any(
                    _distinguishes(machine, state, other, seq) for seq in w_s
                ), f"W_{state} does not distinguish {other}"


def test_state_cover_reaches_every_state() -> None:
    for machine in corpus_machines():
        cover = state_cover(machine)
        assert set(cover) == set(machine.states)
        for state, access in cover.items():
            assert machine.state_after(access) == state
        t_cover = transition_cover(machine)
        reached = {machine.state_after(seq) for seq in t_cover}
        assert reached == set(machine.states)


def test_suites_pass_the_specification() -> None:
    for machine in corpus_machines():
        for suite in (
            w_method_suite(machine, 1),
            wp_method_suite(machine, 1),
            hsi_method_suite(machine, 1),
        ):
            result = run_suite(suite, MachineAdapter(machine))
            assert result.passed
            for case in suite.cases:
                assert case.expected == machine.run(case.inputs)


def test_harmonized_identifiers_properties() -> None:
    for machine in corpus_machines():
        identifiers = harmonized_state_identifiers(machine)
        assert set(identifiers) == set(machine.states)
        for first, second in combinations(sorted(machine.states), 2):
            # HSI(first) distinguishes first from second.
            assert any(
                _distinguishes(machine, first, second, seq)
                for seq in identifiers[first]
            ), f"HSI({first}) does not distinguish {second}"
            # Harmonization: a shared distinguishing sequence.
            common = identifiers[first] & identifiers[second]
            assert any(
                _distinguishes(machine, first, second, seq) for seq in common
            ), f"HSI({first}) and HSI({second}) share no distinguishing sequence"


def test_hsi_suite_not_larger_than_w() -> None:
    for machine in corpus_machines():
        w_suite = w_method_suite(machine, 1)
        hsi_suite = hsi_method_suite(machine, 1)
        assert len(hsi_suite) <= len(w_suite)
        assert hsi_suite.method == "HSI"


def test_hsi_mutant_kill_k0_and_k1() -> None:
    for machine in corpus_machines():
        for k in (0, 1):
            mutants = generate_mutants(machine, max_extra_states=k)
            report = evaluate_kill(machine, hsi_method_suite(machine, k), mutants)
            assert report.kill_rate == 1.0, report.survivors[:3]
            assert report.survivors == ()


def test_hsi_mutant_kill_random_family() -> None:
    for seed, n_states, n_inputs, n_outputs in [
        (11, 3, 2, 2),
        (12, 4, 3, 2),
        (13, 5, 2, 3),
        (14, 6, 3, 3),
    ]:
        machine = random_machine(seed, n_states, n_inputs, n_outputs)
        mutants = generate_mutants(machine, max_extra_states=1)
        report = evaluate_kill(machine, hsi_method_suite(machine, 1), mutants)
        assert report.kill_rate == 1.0, report.survivors[:3]


def test_wp_suite_not_larger_than_w() -> None:
    for machine in corpus_machines():
        w_suite = w_method_suite(machine, 1)
        wp_suite = wp_method_suite(machine, 1)
        assert len(wp_suite) <= len(w_suite)
        assert wp_suite.total_steps <= w_suite.total_steps


def test_mutant_kill_k0_output_and_transfer() -> None:
    for machine in corpus_machines():
        mutants = generate_mutants(machine, max_extra_states=0)
        for suite in (w_method_suite(machine, 0), wp_method_suite(machine, 0)):
            report = evaluate_kill(machine, suite, mutants)
            assert report.kill_rate == 1.0, report.survivors[:3]


def test_mutant_kill_k1_full_fault_domain() -> None:
    for machine in corpus_machines():
        mutants = generate_mutants(machine, max_extra_states=1)
        for suite in (w_method_suite(machine, 1), wp_method_suite(machine, 1)):
            report = evaluate_kill(machine, suite, mutants)
            assert report.kill_rate == 1.0, report.survivors[:3]
            assert report.survivors == ()


def test_mutant_kill_random_family() -> None:
    for seed, n_states, n_inputs, n_outputs in [
        (11, 3, 2, 2),
        (12, 4, 3, 2),
        (13, 5, 2, 3),
        (14, 6, 3, 3),
    ]:
        machine = random_machine(seed, n_states, n_inputs, n_outputs)
        mutants = generate_mutants(machine, max_extra_states=1)
        suite = wp_method_suite(machine, 1)
        # evaluate_kill is generic; int-symbol machines go through the
        # object-typed path inside the library.
        report = evaluate_kill(machine, suite, mutants)
        assert report.kill_rate == 1.0, report.survivors[:3]


def test_suite_size_growth_with_k() -> None:
    machine = pin_lock()
    sizes = [len(wp_method_suite(machine, k)) for k in (0, 1, 2)]
    assert sizes[0] < sizes[1] < sizes[2]


def test_protocol_machine_suite_sizes() -> None:
    machine = protocol_machine()
    w_suite = w_method_suite(machine, 1)
    wp_suite = wp_method_suite(machine, 1)
    hsi_suite = hsi_method_suite(machine, 1)
    # HSI(s) ⊆ W_s ⊆ W, so suite sizes are ordered; on this
    # machine W_s = W throughout and the HSI reduction is strict.
    assert len(hsi_suite) < len(wp_suite) <= len(w_suite)
