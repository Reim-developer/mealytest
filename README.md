# mealytest

FSM conformance testing with k-complete test suites for Mealy
machines. Given a Mealy-machine specification, mealytest generates
a finite test suite with a completeness guarantee: a complete
deterministic implementation with at most n + k states (n =
specification state count) and a reliable reset passes the suite
if and only if it is behaviorally equivalent to the specification.

## Installation

```sh
uv add mealytest        # or: pip install mealytest
```

Python 3.10 or later is required. The library has no runtime
dependencies.

## Quick start

```python
from mealytest import (
    MachineAdapter,
    MachineBuilder,
    run_suite,
    wp_method_suite,
)

# Specification: a two-state vending controller.
builder = MachineBuilder("idle")
builder.add_transition("idle", "coin", "paid", "none")
builder.add_transition("idle", "select", "idle", "none")
builder.add_transition("idle", "refund", "idle", "none")
builder.add_transition("paid", "coin", "paid", "none")
builder.add_transition("paid", "select", "idle", "vend")
builder.add_transition("paid", "refund", "idle", "change")
spec = builder.build()

# Generate a suite complete for implementations with at most one
# extra state (k = 1).
suite = wp_method_suite(spec, extra_states=1)
print(len(suite), "cases,", suite.total_steps, "steps")

# Run it against an implementation adapter (reset + step).
result = run_suite(suite, MachineAdapter(spec))
assert result.passed
```

An adapter is any object with `reset() -> None` and
`step(symbol) -> output`. Suites can also be emitted as pytest
modules and generated from JSON specification files through the
CLI:

```sh
mealytest check spec.json
mealytest generate spec.json --adapter myimpl:make_adapter -o test_conformance.py
mealytest mutants spec.json --k 1
```

## pytest plugin

The package registers a pytest plugin. A marked test receives
one pytest item per generated conformance case:

```python
import pytest
from mealytest import Adapter, TestCase
from mealytest.pytest_plugin import assert_conformance


@pytest.fixture
def mealytest_adapter() -> Adapter[str, str]:
    return make_my_adapter()


@pytest.mark.conformance(SPEC, k=1, method="hsi")
def test_vending(
    mealytest_adapter: Adapter[str, str],
    conformance_case: TestCase[str, str],
) -> None:
    assert_conformance(mealytest_adapter, conformance_case)
```

`SPEC` is a `MealyMachine` or a path to a JSON specification
file. `--mealytest-k` and `--mealytest-method` set defaults
for markers that do not specify them; marker arguments take
precedence. A failing case names the first divergent step:
its index, the input, the expected and actual outputs, and
the input prefix. See `examples/pytest_plugin/` for a
complete project.

## Fault model and guarantee

Conformance is decided under an explicit fault model:

- implementations are complete deterministic Mealy machines over
  the specification alphabets;
- the implementation has at most n + k states;
- the implementation provides a reliable reset to its initial
  state.

Specifications must be complete, minimal, and fully reachable;
violations are reported with the offending states named, and
`minimize()`, `prune_unreachable()`, and `with_sink_state()`
provide the standard repairs. Under these conditions the
W-method suite $P \cdot \Sigma^{\le k+1} \cdot W$, the
Wp-method suite, and the HSI-method suite are $k$-complete
(Vasilevskii 1973; Chow 1978; Fujiwara et al. 1991; Luo,
Petrenko, and Bochmann 1994). See `docs/theory.md` for the
formal statement.

The mutant engine makes the guarantee empirical: it enumerates
output faults, transfer faults, and extra-state faults, and
reports the suite kill rate. A surviving non-equivalent mutant
inside the fault domain is a defect in the suite, and the
library's own verification corpus requires a kill rate of 1.0.

## Documentation

- `docs/api.md` — API reference.
- `docs/theory.md` — fault model, completeness theorem,
  assumptions, and suite-size behavior.
- `examples/` — runnable examples, executed in CI.

## License

Apache-2.0. See `LICENSE` and `NOTICE`.
