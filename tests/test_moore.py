"""Moore machine model, suites, mutants, JSON, and CLI tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest
from corpus import moore_corpus, moore_tiny_two, output_only_pair, traffic_light
from mealytest import (
    Adapter,
    IncompleteMachineError,
    InvalidMachineError,
    MealyMachine,
    MooreMachine,
    MooreMachineAdapter,
    MooreMachineBuilder,
    MooreTransition,
    MutantKind,
    NonMinimalMachineError,
    SpecFormatError,
    distinguishing_sequence,
    dump_any_spec,
    equivalent,
    evaluate_kill,
    generate_mutants,
    hsi_method_suite,
    is_minimal,
    load_any_spec,
    load_spec,
    minimize,
    prune_unreachable,
    require_testable,
    run_suite,
    validate,
    w_method_suite,
    with_sink_state,
    wp_method_suite,
)
from mealytest.cli import main as cli_main


def test_moore_construction_validation() -> None:
    # Missing state output.
    with pytest.raises(InvalidMachineError, match="has no output"):
        MooreMachine(
            states=frozenset({"A", "B"}),
            initial="A",
            inputs=frozenset({"x"}),
            outputs=frozenset({"0"}),
            transitions=(MooreTransition("A", "x", "B"),),
            state_outputs=(("A", "0"),),
        )
    # Duplicate state output.
    with pytest.raises(InvalidMachineError, match="two declared outputs"):
        MooreMachine(
            states=frozenset({"A"}),
            initial="A",
            inputs=frozenset({"x"}),
            outputs=frozenset({"0", "1"}),
            transitions=(),
            state_outputs=(("A", "0"), ("A", "1")),
        )
    # Output outside the alphabet.
    with pytest.raises(InvalidMachineError, match="not in the output alphabet"):
        MooreMachine(
            states=frozenset({"A"}),
            initial="A",
            inputs=frozenset({"x"}),
            outputs=frozenset({"0"}),
            transitions=(),
            state_outputs=(("A", "9"),),
        )
    # Builder: transition endpoint without a declared output.
    builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder("A", "0")
    builder.add_transition("A", "x", "B")
    with pytest.raises(InvalidMachineError, match="has no output"):
        builder.build()


def test_moore_observe_and_conversion() -> None:
    machine = traffic_light()
    assert machine.initial_output == "green"
    assert machine.output_of("red") == "red"
    assert machine.observe(("tick", "tick", "hold")) == (
        "green",
        "yellow",
        "red",
        "red",
    )
    assert machine.run(("tick", "tick")) == ("yellow", "red")
    assert machine.state_after(("tick", "tick", "tick")) == "green"
    converted = machine.to_mealy()
    for sequence in [(), ("tick",), ("hold", "tick"), ("tick",) * 4]:
        assert machine.observe(sequence) == (
            machine.initial_output,
            *converted.run(sequence),
        )


def test_moore_minimality_uses_state_outputs() -> None:
    machine = output_only_pair()
    assert is_minimal(machine)
    assert validate(machine).ok
    require_testable(machine)
    # The converted Mealy machine identifies A and B.
    converted = machine.to_mealy()
    assert not is_minimal(converted)
    with pytest.raises(NonMinimalMachineError):
        require_testable(converted)
    # The empty sequence distinguishes A from B under Moore
    # observation; no Mealy sequence does.
    assert distinguishing_sequence(machine, "A", "B") == ()
    assert distinguishing_sequence(converted, "A", "B") is None


def test_moore_minimize_and_prune() -> None:
    builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder("A", "0")
    builder.add_state("B", "0")
    builder.add_state("C", "1")
    builder.add_state("D", "1")  # unreachable
    for source in ("A", "B"):
        builder.add_transition(source, "x", "C")
        builder.add_transition(source, "y", source)
    builder.add_transition("C", "x", "A")
    builder.add_transition("C", "y", "B")
    builder.add_transition("D", "x", "D")
    builder.add_transition("D", "y", "D")
    machine = builder.build()
    report = validate(machine)
    assert not report.minimal
    assert report.equivalent_groups == (("A", "B"),)
    assert report.unreachable == ("D",)
    pruned = prune_unreachable(machine)
    assert pruned.states == frozenset({"A", "B", "C"})
    quotient, mapping = minimize(pruned)
    assert len(quotient.states) == 2
    assert mapping["A"] == mapping["B"]
    assert equivalent(quotient, pruned)
    assert validate(quotient).ok


def test_moore_equivalence_requires_initial_output() -> None:
    # The initial state is never re-entered, so the converted
    # Mealy behavior does not determine the initial output: the
    # two machines convert to equivalent Mealy machines but are
    # not Moore-equivalent.
    def build(initial_output: str) -> MooreMachine[str, str, str]:
        builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder(
            "A", initial_output
        )
        builder.add_state("B", "1")
        # C keeps the output alphabet {0, 1} for both machines; it
        # is unreachable and behaviorally inert.
        builder.add_state("C", "0")
        builder.add_transition("A", "x", "B")
        builder.add_transition("A", "y", "B")
        builder.add_transition("B", "x", "B")
        builder.add_transition("B", "y", "B")
        builder.add_transition("C", "x", "C")
        builder.add_transition("C", "y", "C")
        return builder.build()

    first = build("0")
    second = build("1")
    assert equivalent(first.to_mealy(), second.to_mealy())
    assert not equivalent(first, second)
    assert equivalent(first, first)
    mixed = cast("MealyMachine[str, str, str]", cast(object, first))
    with pytest.raises(InvalidMachineError, match="cannot compare"):
        equivalent(first.to_mealy(), mixed)


def test_moore_with_sink_state() -> None:
    builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder("A", "0")
    builder.add_state("B", "1")
    builder.add_transition("A", "x", "B")
    builder.add_transition("B", "x", "A")
    builder.add_transition("B", "y", "B")
    machine = builder.build()
    assert not machine.is_complete()
    with pytest.raises(IncompleteMachineError):
        require_testable(machine)
    completed = with_sink_state(machine, "sink", "0")
    assert completed.is_complete()
    assert completed.output_of("sink") == "0"
    assert completed.observe(("y",)) == ("0", "0")


def test_moore_suites_pass_specification() -> None:
    for machine in moore_corpus():
        for suite in (
            w_method_suite(machine, 1),
            wp_method_suite(machine, 1),
            hsi_method_suite(machine, 1),
        ):
            assert suite.spec_kind == "moore"
            result = run_suite(suite, MooreMachineAdapter(machine))
            assert result.passed
            for case in suite.cases:
                assert case.initial_expected == machine.initial_output
                assert case.expected == machine.run(case.inputs)


class _WrongInitialAdapter:
    """Moore adapter whose initial output is wrong; steps behave."""

    def __init__(self, machine: MooreMachine[str, str, str]) -> None:
        self._inner = MooreMachineAdapter(machine)
        self._machine = machine

    def reset(self) -> None:
        self._inner.reset()

    def initial_output(self) -> str:
        return "bogus"

    def step(self, symbol: str) -> str:
        return self._inner.step(symbol)


class _StepOnlyAdapter:
    """Adapter without initial_output (a Mealy-shaped adapter)."""

    def __init__(self, machine: MooreMachine[str, str, str]) -> None:
        self._inner = MooreMachineAdapter(machine)

    def reset(self) -> None:
        self._inner.reset()

    def step(self, symbol: str) -> str:
        return self._inner.step(symbol)


def test_moore_initial_output_divergence_reported() -> None:
    machine = traffic_light()
    suite = wp_method_suite(machine, 1)
    result = run_suite(suite, _WrongInitialAdapter(machine))
    assert not result.passed
    for failure in result.failures:
        assert failure.first_mismatch == -1
        assert failure.initial_actual == "bogus"
        # Steps were still executed for diagnosis.
        assert failure.actual == machine.run(failure.case.inputs)


def test_moore_suite_requires_initial_output_method() -> None:
    machine = traffic_light()
    suite = wp_method_suite(machine, 0)
    adapter: Adapter[str, str] = _StepOnlyAdapter(machine)
    with pytest.raises(TypeError, match="initial_output"):
        run_suite(suite, adapter)


def test_moore_mutant_kill_k0_and_k1() -> None:
    for machine in moore_corpus():
        for k in (0, 1):
            mutants = generate_mutants(machine, max_extra_states=k)
            for suite in (
                w_method_suite(machine, k),
                wp_method_suite(machine, k),
                hsi_method_suite(machine, k),
            ):
                report = evaluate_kill(machine, suite, mutants)
                assert report.kill_rate == 1.0, report.survivors[:3]
                assert report.survivors == ()


def test_moore_initial_output_mutant_killed() -> None:
    machine = traffic_light()
    mutants = generate_mutants(machine, max_extra_states=0)
    initial_mutants = [
        m
        for m in mutants
        if m.kind is MutantKind.STATE_OUTPUT
        and m.initial_output != machine.initial_output
    ]
    assert initial_mutants, "no wrong-initial-output mutant generated"
    report = evaluate_kill(machine, wp_method_suite(machine, 0), mutants)
    assert report.kill_rate == 1.0
    for mutant in initial_mutants:
        assert mutant not in report.survivors


def test_moore_json_roundtrip(tmp_path: Path) -> None:
    machine = traffic_light()
    path = tmp_path / "light.json"
    dump_any_spec(machine, path, name="traffic-light")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["kind"] == "moore"
    loaded = load_any_spec(path)
    assert isinstance(loaded, MooreMachine)
    assert equivalent(loaded, machine)
    assert loaded.state_outputs == machine.state_outputs or dict(
        loaded.state_outputs
    ) == dict(machine.state_outputs)
    with pytest.raises(SpecFormatError, match="load_any_spec"):
        load_spec(path)


def test_moore_json_rejects_transition_output(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "kind": "moore",
                "states": ["A"],
                "initial": "A",
                "inputs": ["x"],
                "outputs": ["0"],
                "state_outputs": {"A": "0"},
                "transitions": [
                    {"from": "A", "input": "x", "to": "A", "output": "0"}
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SpecFormatError, match="state_outputs"):
        load_any_spec(path)


def test_moore_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "light.json"
    dump_any_spec(traffic_light(), path)
    assert cli_main(["check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "kind: moore" in out
    assert "verdict: OK" in out
    assert cli_main(["mutants", str(path), "--k", "1"]) == 0
    out = capsys.readouterr().out
    assert "kill rate: 1.0000" in out
    generated = tmp_path / "test_light.py"
    assert (
        cli_main(
            [
                "generate",
                str(path),
                "--adapter",
                "myimpl:make_adapter",
                "-o",
                str(generated),
            ]
        )
        == 0
    )
    text = generated.read_text(encoding="utf-8")
    assert "initial_output()" in text
    assert "Moore specification" in text


def test_mealy_machine_unaffected() -> None:
    # Mealy suites carry no initial-output check.
    mealy: MealyMachine[str, str, str] = moore_tiny_two().to_mealy()
    suite = wp_method_suite(mealy, 0)
    assert suite.spec_kind == "mealy"
    assert all(case.initial_expected is None for case in suite.cases)
