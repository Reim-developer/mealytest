"""pytest plugin: k-complete conformance tests as pytest items.

Usage:

    import pytest
    from mealytest import MachineAdapter
    from mealytest.pytest_plugin import assert_conformance

    @pytest.fixture
    def mealytest_adapter():
        return MachineAdapter(my_implementation)

    @pytest.mark.conformance(spec, k=1, method="wp")
    def test_conformance(mealytest_adapter, conformance_case):
        assert_conformance(mealytest_adapter, conformance_case)

The marker generates the conformance suite for ``spec`` (a
MealyMachine or a path to a JSON specification file) and
parametrizes the test with one pytest item per generated case.
``--mealytest-k`` and ``--mealytest-method`` set defaults for
markers that do not specify them; marker arguments take
precedence over command-line options.

The plugin is inert for tests that do not request the
``conformance_case`` fixture.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import cast

import pytest

from mealytest.errors import MealytestError
from mealytest.model import InputT, MealyMachine, OutputT
from mealytest.spec_io import load_spec
from mealytest.suites import (
    Adapter,
    TestCase,
    TestSuite,
    hsi_method_suite,
    w_method_suite,
    wp_method_suite,
)

_METHODS = ("w", "wp", "hsi")
_DEFAULT_K = 1
_DEFAULT_METHOD = "wp"

_suite_cache: dict[tuple[object, int, str], TestSuite[object, object]] = {}


class ConformanceFailure(AssertionError):
    """A conformance case diverged from the specification.

    Attributes name the first divergent step: its index, the input
    applied, the expected and actual outputs, and the input prefix
    up to and including the divergent step.
    """

    def __init__(
        self,
        case: TestCase[object, object],
        actual: tuple[object, ...],
        step_index: int,
    ) -> None:
        self.case = case
        self.actual = actual
        self.step_index = step_index
        self.input_symbol: object = case.inputs[step_index]
        self.expected_output: object = case.expected[step_index]
        self.actual_output: object = actual[step_index]
        self.input_prefix: tuple[object, ...] = case.inputs[: step_index + 1]
        super().__init__(
            "conformance divergence at step index "
            f"{step_index}: input {self.input_symbol!r} expected "
            f"{self.expected_output!r}, got {self.actual_output!r}; "
            f"input prefix: {self.input_prefix!r}; "
            f"case inputs: {case.inputs!r}; "
            f"expected outputs: {case.expected!r}; "
            f"actual outputs: {actual!r}"
        )


def assert_conformance(
    adapter: Adapter[InputT, OutputT],
    case: TestCase[InputT, OutputT],
) -> None:
    """Run one conformance case; raise ConformanceFailure on the
    first divergent step."""
    adapter.reset()
    actual: list[OutputT] = []
    for index, symbol in enumerate(case.inputs):
        output = adapter.step(symbol)
        actual.append(output)
        if output != case.expected[index]:
            raise ConformanceFailure(
                cast("TestCase[object, object]", case),
                cast("tuple[object, ...]", tuple(actual)),
                index,
            )


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--mealytest-k",
        action="store",
        type=int,
        default=None,
        dest="mealytest_k",
        metavar="K",
        help="extra-state bound for conformance suites "
        "(marker k takes precedence; default 1)",
    )
    parser.addoption(
        "--mealytest-method",
        action="store",
        choices=list(_METHODS),
        default=None,
        dest="mealytest_method",
        metavar="METHOD",
        help="suite method: w, wp, or hsi "
        "(marker method takes precedence; default wp)",
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "conformance(spec, k=1, method='wp'): generate k-complete "
        "conformance cases for spec (a MealyMachine or a JSON spec "
        "path); the test receives them via the conformance_case "
        "fixture",
    )


@pytest.fixture
def conformance_case(request: pytest.FixtureRequest) -> TestCase[object, object]:
    """One generated conformance case (parametrized by the
    conformance marker)."""
    param = getattr(request, "param", None)
    if param is None:  # pragma: no cover - guarded in generate_tests
        raise pytest.UsageError(
            "conformance_case requires @pytest.mark.conformance(spec, ...)"
        )
    return cast("TestCase[object, object]", param)


def _resolve_spec(
    raw: object, definition_path: Path
) -> MealyMachine[object, object, object]:
    if isinstance(raw, MealyMachine):
        return cast(
            "MealyMachine[object, object, object]", cast(object, raw)
        )
    if isinstance(raw, (str, Path)):
        path = Path(raw)
        if not path.is_absolute():
            candidate = definition_path.parent / path
            if candidate.exists():
                path = candidate
        return cast(
            "MealyMachine[object, object, object]", load_spec(str(path))
        )
    raise pytest.UsageError(
        "conformance marker spec must be a MealyMachine or a path "
        f"to a JSON specification file, got {type(raw).__name__}"
    )


def _cache_key(raw: object, definition_path: Path) -> object:
    if isinstance(raw, MealyMachine):
        return cast(
            object,
            cast("MealyMachine[object, object, object]", cast(object, raw)),
        )
    path = Path(cast("str | Path", raw))
    if not path.is_absolute():
        candidate = definition_path.parent / path
        if candidate.exists():
            path = candidate
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return ("json", str(path.resolve()), digest)


def _generate_suite(
    raw: object, definition_path: Path, extra_states: int, method: str
) -> TestSuite[object, object]:
    key = (_cache_key(raw, definition_path), extra_states, method)
    cached = _suite_cache.get(key)
    if cached is not None:
        return cached
    machine = _resolve_spec(raw, definition_path)
    try:
        if method == "w":
            suite = w_method_suite(machine, extra_states=extra_states)
        elif method == "hsi":
            suite = hsi_method_suite(machine, extra_states=extra_states)
        else:
            suite = wp_method_suite(machine, extra_states=extra_states)
    except (MealytestError, ValueError) as exc:
        raise pytest.UsageError(f"conformance suite generation failed: {exc}") from exc
    _suite_cache[key] = suite
    return suite


def _marker_value(marker: pytest.Mark, name: str) -> object:
    return marker.kwargs.get(name)


def _resolve_k(marker: pytest.Mark, config: pytest.Config) -> int:
    marker_k = _marker_value(marker, "k")
    if marker_k is not None:
        if isinstance(marker_k, bool) or not isinstance(marker_k, int):
            raise pytest.UsageError(
                f"conformance marker k must be an int, got {marker_k!r}"
            )
        if marker_k < 0:
            raise pytest.UsageError(
                f"conformance marker k must be non-negative, got {marker_k}"
            )
        return marker_k
    cli_k = cast("int | None", config.getoption("mealytest_k"))
    if cli_k is not None:
        if cli_k < 0:
            raise pytest.UsageError(
                f"--mealytest-k must be non-negative, got {cli_k}"
            )
        return cli_k
    return _DEFAULT_K


def _resolve_method(marker: pytest.Mark, config: pytest.Config) -> str:
    marker_method = _marker_value(marker, "method")
    if marker_method is not None:
        if marker_method not in _METHODS:
            raise pytest.UsageError(
                "conformance marker method must be one of "
                f"{_METHODS}, got {marker_method!r}"
            )
        return cast("str", marker_method)
    cli_method = cast("str | None", config.getoption("mealytest_method"))
    if cli_method is not None:
        return cli_method
    return _DEFAULT_METHOD


def _case_id(index: int, case: TestCase[object, object]) -> str:
    rendered = ",".join(repr(symbol) for symbol in case.inputs)
    return f"case{index:03d}[{rendered}]"


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "conformance_case" not in metafunc.fixturenames:
        return
    marker = metafunc.definition.get_closest_marker("conformance")
    if marker is None:
        raise pytest.UsageError(
            "conformance_case requires @pytest.mark.conformance(spec, ...)"
        )
    if marker.args:
        raw_spec: object = marker.args[0]
    else:
        raw_spec = marker.kwargs.get("spec")
    if raw_spec is None:
        raise pytest.UsageError(
            "conformance marker requires a spec argument "
            "(MealyMachine or JSON spec path)"
        )
    extra_states = _resolve_k(marker, metafunc.config)
    method = _resolve_method(marker, metafunc.config)
    suite = _generate_suite(
        raw_spec, metafunc.definition.path, extra_states, method
    )
    metafunc.parametrize(
        "conformance_case",
        list(suite.cases),
        ids=[_case_id(index, case) for index, case in enumerate(suite.cases)],
    )


__all__ = ["ConformanceFailure", "assert_conformance"]
