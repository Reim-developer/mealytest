"""pytest plugin tests (pytester): marker parametrization,
divergence reporting, option precedence, JSON specs, inertness."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from corpus import pin_lock, vending_machine
from mealytest import hsi_method_suite, w_method_suite, wp_method_suite

_SPEC_MODULE = '''
from mealytest import MachineBuilder


def make_spec():
    builder = MachineBuilder("idle")
    builder.add_transition("idle", "coin", "paid", "none")
    builder.add_transition("idle", "select", "idle", "none")
    builder.add_transition("idle", "refund", "idle", "none")
    builder.add_transition("paid", "coin", "paid", "none")
    builder.add_transition("paid", "select", "idle", "vend")
    builder.add_transition("paid", "refund", "idle", "change")
    return builder.build()


SPEC = make_spec()
'''

_PASSING_TEST = (
    _SPEC_MODULE
    + '''
import pytest
from mealytest import MachineAdapter
from mealytest.pytest_plugin import assert_conformance


@pytest.fixture
def mealytest_adapter():
    return MachineAdapter(SPEC)


@pytest.mark.conformance(SPEC, k=1, method="wp")
def test_vending(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''
)

_FAULTY_TEST = (
    _SPEC_MODULE
    + '''
import pytest
from mealytest import MachineAdapter, MachineBuilder
from mealytest.pytest_plugin import assert_conformance


def make_faulty():
    # Refund fault: paid + refund emits "none" instead of "change".
    builder = MachineBuilder("idle")
    builder.add_transition("idle", "coin", "paid", "none")
    builder.add_transition("idle", "select", "idle", "none")
    builder.add_transition("idle", "refund", "idle", "none")
    builder.add_transition("paid", "coin", "paid", "none")
    builder.add_transition("paid", "select", "idle", "vend")
    builder.add_transition("paid", "refund", "idle", "none")
    return builder.build()


@pytest.fixture
def mealytest_adapter():
    return MachineAdapter(make_faulty())


@pytest.mark.conformance(SPEC, k=1, method="wp")
def test_vending(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''
)


def test_plugin_passing_sut(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_vending=_PASSING_TEST)
    result = pytester.runpytest_inprocess("-q")
    expected = len(wp_method_suite(vending_machine(), 1))
    result.assert_outcomes(passed=expected)


def test_plugin_failing_sut_reports_divergence(
    pytester: pytest.Pytester,
) -> None:
    pytester.makepyfile(test_vending=_FAULTY_TEST)
    result = pytester.runpytest_inprocess("-q")
    outcomes = result.parseoutcomes()
    assert outcomes.get("failed", 0) >= 1
    output = result.stdout.str()
    assert "conformance divergence at step index" in output
    assert "input 'refund' expected 'change', got 'none'" in output
    assert "input prefix:" in output


def test_plugin_cli_k_override(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_vending=_PASSING_TEST.replace(
            '@pytest.mark.conformance(SPEC, k=1, method="wp")',
            "@pytest.mark.conformance(SPEC)",
        )
    )
    result = pytester.runpytest_inprocess("-q", "--mealytest-k", "0")
    result.assert_outcomes(passed=len(wp_method_suite(vending_machine(), 0)))


def test_plugin_marker_k_beats_cli(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_vending=_PASSING_TEST)
    result = pytester.runpytest_inprocess("-q", "--mealytest-k", "0")
    result.assert_outcomes(passed=len(wp_method_suite(vending_machine(), 1)))


def test_plugin_method_option(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_vending=_PASSING_TEST.replace(
            '@pytest.mark.conformance(SPEC, k=1, method="wp")',
            "@pytest.mark.conformance(SPEC, k=1)",
        )
    )
    result = pytester.runpytest_inprocess("-q", "--mealytest-method", "hsi")
    result.assert_outcomes(passed=len(hsi_method_suite(vending_machine(), 1)))


def test_plugin_w_method_marker(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_vending=_PASSING_TEST.replace(
            '@pytest.mark.conformance(SPEC, k=1, method="wp")',
            '@pytest.mark.conformance(SPEC, k=1, method="w")',
        )
    )
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=len(w_method_suite(vending_machine(), 1)))


def test_plugin_json_spec_marker(pytester: pytest.Pytester) -> None:
    pytester.makefile(
        ".json",
        pin_lock=(
            Path(__file__).parent.parent / "examples" / "pin_lock.json"
        ).read_text(encoding="utf-8"),
    )
    pytester.makepyfile(
        test_pin='''
import pytest
from mealytest import MachineAdapter, load_spec
from mealytest.pytest_plugin import assert_conformance


@pytest.fixture
def mealytest_adapter():
    return MachineAdapter(load_spec("pin_lock.json"))


@pytest.mark.conformance("pin_lock.json", k=1, method="hsi")
def test_pin(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''
    )
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=len(hsi_method_suite(pin_lock(), 1)))


def test_plugin_inert_without_marker(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_plain='''
def test_plain():
    assert 1 + 1 == 2
'''
    )
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=1)
    assert "conformance" not in result.stdout.str()


def test_plugin_case_without_marker_is_usage_error(
    pytester: pytest.Pytester,
) -> None:
    pytester.makepyfile(
        test_missing='''
def test_missing(conformance_case):
    assert conformance_case is not None
'''
    )
    result = pytester.runpytest_inprocess("-q")
    assert result.ret != 0
    assert "conformance_case requires" in result.stdout.str()


def test_plugin_case_ids_are_readable(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_vending=_PASSING_TEST)
    result = pytester.runpytest_inprocess("--collect-only", "-q")
    output = result.stdout.str()
    assert "case000[" in output
    assert "'coin'" in output


def test_plugin_example_project_runs_green() -> None:
    example_dir = Path(__file__).parent.parent / "examples" / "pytest_plugin"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", str(example_dir), "-q", "-o", "addopts="],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    expected = len(wp_method_suite(vending_machine(), 1))
    assert f"{expected} passed" in completed.stdout


_MOORE_TEST = '''
import pytest
from mealytest import MooreMachineAdapter, MooreMachineBuilder
from mealytest.pytest_plugin import assert_conformance


def make_spec():
    builder = MooreMachineBuilder("green", "green")
    builder.add_state("yellow", "yellow")
    builder.add_state("red", "red")
    builder.add_transition("green", "tick", "yellow")
    builder.add_transition("green", "hold", "green")
    builder.add_transition("yellow", "tick", "red")
    builder.add_transition("yellow", "hold", "yellow")
    builder.add_transition("red", "tick", "green")
    builder.add_transition("red", "hold", "red")
    return builder.build()


SPEC = make_spec()


@pytest.fixture
def mealytest_adapter():
    return MooreMachineAdapter(SPEC)


@pytest.mark.conformance(SPEC, k=1, method="hsi")
def test_light(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''


def test_plugin_moore_marker(pytester: pytest.Pytester) -> None:
    from corpus import traffic_light

    pytester.makepyfile(test_light=_MOORE_TEST)
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=len(hsi_method_suite(traffic_light(), 1)))


def test_plugin_moore_initial_divergence(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_light=_MOORE_TEST.replace(
            "    return MooreMachineAdapter(SPEC)",
            """
    class WrongInitial(MooreMachineAdapter):
        def initial_output(self):
            return "purple"

    return WrongInitial(SPEC)""",
        )
    )
    result = pytester.runpytest_inprocess("-q")
    outcomes = result.parseoutcomes()
    assert outcomes.get("failed", 0) >= 1
    output = result.stdout.str()
    assert "conformance divergence at initial output" in output
    assert "expected 'green', got 'purple'" in output


def test_plugin_moore_json_marker(pytester: pytest.Pytester) -> None:
    from corpus import traffic_light
    from mealytest import dump_any_spec

    dump_any_spec(traffic_light(), pytester.path / "light.json")
    pytester.makepyfile(
        test_light='''
import pytest
from mealytest import MooreMachineAdapter, load_any_spec
from mealytest.pytest_plugin import assert_conformance


@pytest.fixture
def mealytest_adapter():
    return MooreMachineAdapter(load_any_spec("light.json"))


@pytest.mark.conformance("light.json", k=1, method="wp")
def test_light(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''
    )
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=len(wp_method_suite(traffic_light(), 1)))


_EFSM_TEST = '''
import pytest
from mealytest import EfsmBuilder, InputClass, InputPartition
from mealytest.pytest_plugin import assert_conformance

partition = InputPartition(
    classes=(
        InputClass(symbol="a", representatives=(10, 11)),
        InputClass(symbol="b", representatives=(20,)),
    )
)
builder = EfsmBuilder("A", partition)
builder.add_transition("A", "a", "B", "1")
builder.add_transition("A", "b", "A", "0")
builder.add_transition("B", "a", "A", "0")
builder.add_transition("B", "b", "B", "1")
SPEC = builder.build()


class Sut:
    def __init__(self):
        self.state = "A"

    def reset(self):
        self.state = "A"

    def step(self, symbol):
        abstract = "a" if symbol in (10, 11) else "b"
        table = {
            ("A", "a"): ("B", "1"),
            ("A", "b"): ("A", "0"),
            ("B", "a"): ("A", "0"),
            ("B", "b"): ("B", "1"),
        }
        self.state, output = table[(self.state, abstract)]
        return output


@pytest.fixture
def mealytest_adapter():
    return Sut()


@pytest.mark.conformance(SPEC, k=1, method="wp")
def test_efsm(mealytest_adapter, conformance_case):
    assert_conformance(mealytest_adapter, conformance_case)
'''


def test_plugin_efsm_marker(pytester: pytest.Pytester) -> None:
    from mealytest import EfsmBuilder, InputClass, InputPartition, efsm_suite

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
    spec = builder.build()
    pytester.makepyfile(test_efsm_plugin=_EFSM_TEST)
    result = pytester.runpytest_inprocess("-q")
    result.assert_outcomes(passed=len(efsm_suite(spec, extra_states=1)))
