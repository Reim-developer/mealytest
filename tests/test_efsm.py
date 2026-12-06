"""EFSM input abstraction: partitions, concretized suites,
abstraction probing, JSON, and CLI tests."""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest
from mealytest import (
    Adapter,
    EfsmBuilder,
    EfsmSpec,
    InputClass,
    InputPartition,
    InvalidMachineError,
    MealyMachine,
    SpecFormatError,
    TestSuite,
    Transition,
    check_abstraction,
    dump_any_spec,
    efsm_suite,
    equivalent,
    evaluate_efsm_kill,
    generate_mutants,
    load_any_spec,
    run_suite,
)
from mealytest.cli import main as cli_main

# Concrete inputs are (kind, value) pairs: ("pin", "1234") enters
# a PIN, ("lock", "") presses the lock button.
Concrete = tuple[str, str]

CORRECT_PIN = "1234"


def _partition() -> InputPartition[str, Concrete]:
    return InputPartition(
        classes=(
            InputClass(symbol="correct", representatives=(("pin", CORRECT_PIN),)),
            InputClass(
                symbol="wrong",
                representatives=(
                    ("pin", "0000"),
                    ("pin", "9999"),
                    ("pin", "abcd"),
                ),
            ),
            InputClass(symbol="empty", representatives=(("pin", ""),)),
            InputClass(symbol="lock", representatives=(("lock", ""),)),
        )
    )


def _classify(concrete: Concrete) -> str:
    kind, value = concrete
    if kind == "lock":
        return "lock"
    if value == CORRECT_PIN:
        return "correct"
    if value == "":
        return "empty"
    return "wrong"


def _spec() -> EfsmSpec[str, str, Concrete, str]:
    builder: EfsmBuilder[str, str, Concrete, str] = EfsmBuilder(
        "try0", _partition()
    )
    builder.with_classifier(_classify)
    for state in ("try0", "try1", "try2"):
        builder.add_transition(state, "correct", "open", "granted")
        builder.add_transition(state, "lock", "try0", "ok")
    # "empty" is its own class but behaves like a wrong PIN.
    builder.add_transition("try0", "wrong", "try1", "denied")
    builder.add_transition("try0", "empty", "try1", "denied")
    builder.add_transition("try1", "wrong", "try2", "denied")
    builder.add_transition("try1", "empty", "try2", "denied")
    builder.add_transition("try2", "wrong", "blocked", "locked_out")
    builder.add_transition("try2", "empty", "blocked", "locked_out")
    for symbol in ("correct", "wrong", "empty"):
        builder.add_transition("open", symbol, "open", "ok")
        builder.add_transition("blocked", symbol, "blocked", "locked_out")
    builder.add_transition("open", "lock", "try0", "ok")
    builder.add_transition("blocked", "lock", "try0", "ok")
    return builder.build()


class PinLockSut:
    """Data-aware PIN lock implementation.

    ``backdoor``: a wrong PIN that is nevertheless accepted
    (output non-uniformity). ``free_attempt``: a wrong PIN that
    is denied but does not count as an attempt (transfer
    non-uniformity).
    """

    def __init__(
        self, backdoor: str | None = None, free_attempt: str | None = None
    ) -> None:
        self._backdoor = backdoor
        self._free_attempt = free_attempt
        self._state = "try0"

    def reset(self) -> None:
        self._state = "try0"

    def step(self, symbol: Concrete) -> str:
        kind, value = symbol
        if kind == "lock":
            self._state = "try0"
            return "ok"
        if self._state == "open":
            return "ok"
        if self._state == "blocked":
            return "locked_out"
        if value == CORRECT_PIN or value == self._backdoor:
            self._state = "open"
            return "granted"
        if value == self._free_attempt:
            return "denied"
        nxt = {"try0": "try1", "try1": "try2", "try2": "blocked"}
        self._state = nxt[self._state]
        return "locked_out" if self._state == "blocked" else "denied"


def test_partition_validation() -> None:
    with pytest.raises(InvalidMachineError, match="no representatives"):
        InputClass(symbol="a", representatives=())
    with pytest.raises(InvalidMachineError, match="duplicate abstract symbol"):
        InputPartition(
            classes=(
                InputClass(symbol="a", representatives=(1,)),
                InputClass(symbol="a", representatives=(2,)),
            )
        )
    with pytest.raises(InvalidMachineError, match="belongs to both"):
        InputPartition(
            classes=(
                InputClass(symbol="a", representatives=(1, 2)),
                InputClass(symbol="b", representatives=(2,)),
            )
        )
    partition = _partition()
    assert partition.representative("wrong") == ("pin", "0000")
    assert partition.classify(("pin", "9999")) == "wrong"
    assert partition.classify(("pin", "5555")) is None
    assert partition.concretize(("wrong", "lock")) == (
        ("pin", "0000"),
        ("lock", ""),
    )
    with pytest.raises(InvalidMachineError, match="unknown abstract symbol"):
        partition.representative("bogus")


def test_efsm_spec_validation() -> None:
    spec = _spec()
    assert spec.classify(("pin", "5555")) == "wrong"
    # Abstract machine inputs must match the partition symbols.
    bad_machine: MealyMachine[str, str, str] = MealyMachine(
        states=frozenset({"s"}),
        initial="s",
        inputs=frozenset({"correct"}),
        outputs=frozenset({"ok"}),
        transitions=(Transition("s", "correct", "s", "ok"),),
    )
    with pytest.raises(InvalidMachineError, match="do not match the partition"):
        EfsmSpec(partition=_partition(), machine=bad_machine)
    # Without a classifier, non-representative inputs are rejected.
    bare = EfsmSpec(partition=_partition(), machine=spec.machine)
    with pytest.raises(InvalidMachineError, match="not a representative"):
        bare.classify(("pin", "5555"))


def test_efsm_suite_passes_sound_sut() -> None:
    spec = _spec()
    for method in ("w", "wp", "hsi"):
        suite = efsm_suite(spec, extra_states=1, method=method)
        assert suite.spec_kind == "efsm"
        result = run_suite(suite, PinLockSut())
        assert result.passed, result.failures[:2]
        for case in suite.cases:
            abstract_inputs = tuple(spec.classify(c) for c in case.inputs)
            assert case.expected == spec.machine.run(abstract_inputs)


def test_efsm_mutant_kill() -> None:
    spec = _spec()
    for k in (0, 1):
        mutants = generate_mutants(spec.machine, max_extra_states=k)
        for method in ("w", "wp", "hsi"):
            suite = efsm_suite(spec, extra_states=k, method=method)
            report = evaluate_efsm_kill(spec, suite, mutants)
            assert report.kill_rate == 1.0, report.survivors[:3]
            assert report.survivors == ()


def _tiny_efsm() -> EfsmSpec[str, str, int, str]:
    partition: InputPartition[str, int] = InputPartition(
        classes=(
            InputClass(symbol="a", representatives=(10, 11)),
            InputClass(symbol="b", representatives=(20,)),
        )
    )
    builder: EfsmBuilder[str, str, int, str] = EfsmBuilder("A", partition)
    builder.add_transition("A", "a", "B", "1")
    builder.add_transition("A", "b", "A", "0")
    builder.add_transition("B", "a", "A", "0")
    builder.add_transition("B", "b", "B", "1")
    return builder.build()


def test_efsm_bruteforce_agreement() -> None:
    """Exhaustive verdict agreement over the abstract machine:
    the concretized suite decides abstract equivalence for every
    abstract implementation with at most n + k states."""
    spec = _tiny_efsm()
    abstract = spec.machine
    mapping = {state: idx for idx, state in enumerate(sorted(abstract.states))}
    int_spec = MealyMachine(
        states=frozenset(mapping.values()),
        initial=mapping[abstract.initial],
        inputs=abstract.inputs,
        outputs=abstract.outputs,
        transitions=tuple(
            Transition(
                source=mapping[tr.source],
                input=tr.input,
                target=mapping[tr.target],
                output=tr.output,
            )
            for tr in abstract.transitions
        ),
    )
    inputs = sorted(abstract.inputs)
    outputs = sorted(abstract.outputs)
    impls: list[MealyMachine[int, str, str]] = []
    for n_states in (2, 3):
        pairs = [(s, a) for s in range(n_states) for a in inputs]
        options = [(t, o) for t in range(n_states) for o in outputs]
        for choice in product(options, repeat=len(pairs)):
            impls.append(
                MealyMachine(
                    states=frozenset(range(n_states)),
                    initial=0,
                    inputs=abstract.inputs,
                    outputs=abstract.outputs,
                    transitions=tuple(
                        Transition(source=s, input=a, target=t, output=o)
                        for (s, a), (t, o) in zip(pairs, choice, strict=True)
                    ),
                )
            )
    assert len(impls) == 256 + 46656
    for method in ("w", "wp", "hsi"):
        suite: TestSuite[int, str] = efsm_suite(
            spec, extra_states=1, method=method
        )
        abstract_cases = [
            (tuple(spec.classify(c) for c in case.inputs), case.expected)
            for case in suite.cases
        ]
        for impl in impls:
            expected = equivalent(int_spec, impl)
            actual = all(
                impl.run(abstract_inputs) == expected_outputs
                for abstract_inputs, expected_outputs in abstract_cases
            )
            assert actual == expected, (
                f"concretized suite verdict {actual} != abstract "
                f"equivalence {expected} for impl {impl.transitions}"
            )


def test_check_abstraction_sound_sut() -> None:
    spec = _spec()
    report = check_abstraction(spec, PinLockSut())
    assert report.uniform
    assert report.violations == ()
    assert report.probed == ("wrong",)
    assert set(report.unprobed) == {"correct", "empty", "lock"}


def test_check_abstraction_catches_output_nonuniformity() -> None:
    spec = _spec()
    # "9999" is a backdoor: class "wrong" is not uniform.
    report = check_abstraction(spec, PinLockSut(backdoor="9999"))
    assert not report.uniform
    assert report.violations
    violation = report.violations[0]
    assert violation.symbol == "wrong"
    assert violation.representative == ("pin", "9999")
    assert violation.canonical_outputs != violation.representative_outputs


def test_check_abstraction_catches_transfer_nonuniformity() -> None:
    spec = _spec()
    # "abcd" is denied but does not count as an attempt: same
    # immediate output, different successor state. The
    # characterization suffixes expose the difference.
    report = check_abstraction(spec, PinLockSut(free_attempt="abcd"))
    assert not report.uniform
    assert any(v.representative == ("pin", "abcd") for v in report.violations)


def test_check_abstraction_samples_extend_probing() -> None:
    spec = _spec()
    sut = PinLockSut(backdoor="5555")
    # "5555" is not a partition representative: unprobed by default.
    assert check_abstraction(spec, sut).uniform
    report = check_abstraction(
        spec, sut, samples={"wrong": [("pin", "5555")]}
    )
    assert not report.uniform
    with pytest.raises(InvalidMachineError, match="unknown abstract symbol"):
        check_abstraction(spec, sut, samples={"bogus": [("pin", "1")]})


def test_efsm_json_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "pin.json"
    path.write_text(
        json.dumps(
            {
                "kind": "efsm",
                "name": "pin-lock",
                "states": ["locked", "open"],
                "initial": "locked",
                "outputs": ["denied", "granted", "ok"],
                "partition": {
                    "correct": ["1234"],
                    "wrong": ["0000", "9999"],
                    "lock": [0],
                },
                "transitions": [
                    {
                        "from": "locked",
                        "input": "correct",
                        "to": "open",
                        "output": "granted",
                    },
                    {
                        "from": "locked",
                        "input": "wrong",
                        "to": "locked",
                        "output": "denied",
                    },
                    {
                        "from": "locked",
                        "input": "lock",
                        "to": "locked",
                        "output": "ok",
                    },
                    {
                        "from": "open",
                        "input": "correct",
                        "to": "open",
                        "output": "ok",
                    },
                    {
                        "from": "open",
                        "input": "wrong",
                        "to": "open",
                        "output": "ok",
                    },
                    {
                        "from": "open",
                        "input": "lock",
                        "to": "locked",
                        "output": "ok",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    loaded = load_any_spec(path)
    assert isinstance(loaded, EfsmSpec)
    assert loaded.partition.representative("wrong") == "0000"
    assert cli_main(["check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "kind: efsm" in out
    assert "input classes: 3" in out
    assert "verdict: OK" in out
    assert cli_main(["mutants", str(path), "--k", "1"]) == 0
    out = capsys.readouterr().out
    assert "kill rate: 1.0000" in out
    # Roundtrip through dump_any_spec.
    dumped = tmp_path / "pin2.json"
    dump_any_spec(loaded, dumped)
    reloaded = load_any_spec(dumped)
    assert isinstance(reloaded, EfsmSpec)
    assert equivalent(reloaded.machine, loaded.machine)


def test_efsm_json_rejects_non_scalar_representative(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "kind": "efsm",
                "states": ["s"],
                "initial": "s",
                "outputs": ["ok"],
                "partition": {"a": [["nested"]]},
                "transitions": [
                    {"from": "s", "input": "a", "to": "s", "output": "ok"}
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SpecFormatError, match="JSON scalar"):
        load_any_spec(path)


def test_efsm_adapter_wrapping() -> None:
    spec = _spec()
    adapter: Adapter[Concrete, str] = PinLockSut()
    report = check_abstraction(spec, adapter)
    assert report.uniform
    # wrap_adapter classifies concrete inputs for abstract adapters.
    from mealytest import MachineAdapter

    wrapped = spec.wrap_adapter(MachineAdapter(spec.machine))
    suite = efsm_suite(spec, extra_states=1)
    assert run_suite(suite, wrapped).passed
