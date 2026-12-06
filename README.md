# mealytest

FSM conformance testing with k-complete test suites for Mealy
and Moore machines and EFSM input abstractions. Given a
specification, mealytest generates a finite test suite with a
completeness guarantee: a complete deterministic implementation
with at most n + k states (n = specification state count) and a
reliable reset passes the suite if and only if it is behaviorally
equivalent to the specification. Moore implementations are
observed through the Moore model (initial output plus per-step
outputs); EFSM completeness holds relative to the input
abstraction under its soundness precondition.

## Installation

```sh
uv add mealytest        # or: pip install mealytest
```

Python 3.10 or later is required. The library has no runtime
dependencies. The library does not require the CLI: importing
`mealytest` does not import the CLI module, and the core API is
fully usable without it. The CLI is a separate entry point over
the same package, described below.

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

## Moore machines

A Moore specification's output depends only on its state. The
adapter additionally provides `initial_output()`, the output
observed after reset; every generated case checks it before
applying inputs, and an initial-output divergence is reported
distinctly from step divergences.

```python
from mealytest import (
    MooreMachineAdapter,
    MooreMachineBuilder,
    hsi_method_suite,
    run_suite,
)

builder = MooreMachineBuilder("green", "green")
builder.add_state("yellow", "yellow")
builder.add_state("red", "red")
builder.add_transition("green", "tick", "yellow")
builder.add_transition("green", "hold", "green")
builder.add_transition("yellow", "tick", "red")
builder.add_transition("yellow", "hold", "yellow")
builder.add_transition("red", "tick", "green")
builder.add_transition("red", "hold", "red")
spec = builder.build()

suite = hsi_method_suite(spec, extra_states=1)
print(len(suite), "cases,", suite.total_steps, "steps")
assert run_suite(suite, MooreMachineAdapter(spec)).passed
```

The Moore suite is $k$-complete for implementations with at
most $n + k$ states observed through the Moore model. The
construction attaches the initial-output check to a complete
Mealy suite for the minimized converted machine, with the
bound adjusted for states the conversion identifies (states
distinguished only by their own output); see `docs/theory.md`
for the argument. See `examples/moore_traffic_light.py` for a
complete runnable example with mutant kill reporting.

## EFSM input abstraction

Data-carrying inputs are partitioned into abstract classes.
The abstract machine models behavior per class; generated
cases are concretized with each class's canonical
representative.

```python
from mealytest import (
    EfsmBuilder,
    InputClass,
    InputPartition,
    MachineAdapter,
    efsm_suite,
    run_suite,
)

partition = InputPartition(
    classes=(
        InputClass(symbol="correct", representatives=(("pin", "1234"),)),
        InputClass(
            symbol="wrong",
            representatives=(("pin", "0000"), ("pin", "9999")),
        ),
        InputClass(symbol="lock", representatives=(("lock", ""),)),
    )
)

builder = EfsmBuilder("locked", partition)
builder.add_transition("locked", "correct", "open", "granted")
builder.add_transition("locked", "wrong", "locked", "denied")
builder.add_transition("locked", "lock", "locked", "ok")
builder.add_transition("open", "correct", "open", "ok")
builder.add_transition("open", "wrong", "open", "ok")
builder.add_transition("open", "lock", "locked", "ok")
spec = builder.build()

suite = efsm_suite(spec, extra_states=1)
print(len(suite), "cases,", suite.total_steps, "steps")
# A concrete adapter steps on concrete inputs; here the abstract
# machine itself stands in, wrapped by classification.
adapter = spec.wrap_adapter(MachineAdapter(spec.machine))
assert run_suite(suite, adapter).passed
```

Completeness holds relative to the abstraction: the concrete
system must behave uniformly within each class (the soundness
precondition). `check_abstraction(spec, adapter)` probes that
precondition by sampling several representatives per class and
comparing their behavior; it reports non-uniformity (for
example, a backdoor PIN inside the "wrong" class) as
violations. The probe is sampling evidence, not a proof. See
`examples/efsm_pin_lock.py` for a complete example, including
a deliberately unsound implementation the probe catches.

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

`SPEC` is a `MealyMachine`, a `MooreMachine`, an `EfsmSpec`,
or a path to a JSON specification file of any kind.
`--mealytest-k` and `--mealytest-method` set defaults
for markers that do not specify them; marker arguments take
precedence. A failing case names the first divergent step:
its index, the input, the expected and actual outputs, and
the input prefix; Moore initial-output divergences are named
as such. See `examples/pytest_plugin/` for a
complete project.

## Fault model and guarantee

Conformance is decided under an explicit fault model:

- implementations are complete deterministic machines over the
  specification alphabets (for Moore specifications, observed
  through the Moore model: initial output plus per-step
  outputs);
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
Petrenko, and Bochmann 1994). For EFSM specifications the
guarantee is relative to the input abstraction and requires
its soundness precondition: behavior uniform within each input
class. See `docs/theory.md` for the formal statements,
including the Moore completeness argument and the abstraction
precondition.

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
