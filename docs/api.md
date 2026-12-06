# API reference

## Machines

### `Transition(source, input, target, output)`

Frozen dataclass. One transition: in `source` on `input`, emit
`output` and move to `target`. Generic over state, input, and
output symbol types; symbols must be hashable.

### `MealyMachine(states, initial, inputs, outputs, transitions)`

Frozen dataclass. Construction validates: non-empty state set and
alphabets, initial state in the state set, transition endpoints
and symbols within the declared sets, and determinism (no two
transitions share a (state, input) pair; violations raise
`NondeterminismError`).

Methods:

| Method | Description |
|---|---|
| `step(state, symbol)` | Apply one input; return `(next_state, output)`. Raises `IncompleteMachineError` for undefined transitions. |
| `run(sequence, start=None)` | Output sequence for an input sequence. |
| `state_after(sequence, start=None)` | State reached by an input sequence. |
| `transition(state, symbol)` | The `Transition` or `None`. |
| `is_complete()` | Every (state, input) pair has a transition. |
| `missing_transitions()` | All undefined (state, input) pairs. |
| `reachable_states()` / `unreachable_states()` | Reachability from the initial state. |
| `is_strongly_connected()` | Every state reaches every other state. |

### `MachineBuilder(initial)`

Incremental builder. `add_state(state)` and
`add_transition(source, symbol, target, output)` return the
builder; `build()` returns the machine. States, inputs, and
outputs are collected from the transitions added.

## Validation and repair

### `validate(machine) -> ValidationReport`

Fields: `complete`, `missing`, `minimal`, `equivalent_groups`
(groups of mutually equivalent states, size > 1), `unreachable`,
`strongly_connected`, and the property `ok` (complete, minimal,
fully reachable).

### `require_testable(machine)`

Raises `IncompleteMachineError`, `UnreachableStateError`, or
`NonMinimalMachineError` unless the machine is complete, minimal,
and fully reachable. Error objects name the offending transitions
or states.

### `minimize(machine) -> (machine, mapping)`

Quotient machine by behavioral equivalence, with the mapping from
each original state to its representative. Requires completeness.

### `prune_unreachable(machine)`

The machine restricted to states reachable from the initial
state.

### `with_sink_state(machine, sink, sink_output)`

Completes a partial machine: every missing transition enters
`sink` emitting `sink_output`; the sink loops to itself. This
defines unspecified behavior explicitly as sink entry.

### `is_minimal(machine)`, `equivalent_state_groups(machine)`

Minimality check and the equivalent-state groups.

### `equivalent(a, b) -> bool`

Behavioral equivalence of two complete machines over the same
alphabets, decided by product-machine exploration.

### `distinguishing_sequence(machine, first, second)`

Shortest input sequence whose outputs differ between the two
states, or `None` when the states are equivalent.

## Characterization sets and covers

### `characterization_set(machine) -> frozenset[tuple[Input, ...]]`

A set W of input sequences distinguishing every pair of states:
shortest per-pair distinguishing sequences with greedy redundancy
elimination. Requires a testable machine.

### `partial_characterization_sets(machine) -> Mapping[State, frozenset[...]]`

Per-state sets $W_s$: the subset of $W$ consisting of the
sequences that distinguish state $s$ from at least one other
state. The family $\{W_s\}$ is harmonized: for distinct
$s, t$, $W_s \cap W_t$ contains a sequence distinguishing
$s$ from $t$.

### `harmonized_state_identifiers(machine) -> Mapping[State, frozenset[...]]`

Per-state identifier sets $\mathrm{HSI}(s)$ satisfying, for
every pair of distinct states $s, t$: $\mathrm{HSI}(s)$
distinguishes $s$ from $t$, and
$\mathrm{HSI}(s) \cap \mathrm{HSI}(t)$ contains a sequence
distinguishing $s$ from $t$. Construction: shortest
distinguishing sequence per state pair, then greedy removal
preserving both properties.

### `state_cover(machine) -> Mapping[State, tuple[Input, ...]]`

Shortest access sequence per state (BFS from the initial state).

### `transition_cover(machine) -> frozenset[tuple[Input, ...]]`

State cover extended by one input; reaches every transition.

## Suites

### `w_method_suite(machine, extra_states=0, *, prune_prefixes=True) -> TestSuite`

The W-method suite $P \cdot \Sigma^{\le k+1} \cdot W$, where
$P$ is the state cover, $W$ the characterization set, and
$k$ = `extra_states`.

### `wp_method_suite(machine, extra_states=0, *, prune_prefixes=True) -> TestSuite`

The Wp-method suite: each prefix $\alpha\beta$ ($\alpha$ in
the state cover, $|\beta| \le k+1$) is extended by $W_s$, the
partial characterization set of the state
$s = \delta^*(s_0, \alpha\beta)$ the prefix reaches in the
specification.

### `hsi_method_suite(machine, extra_states=0, *, prune_prefixes=True) -> TestSuite`

The HSI-method suite: each prefix $\alpha\beta$ is extended
by $\mathrm{HSI}(s)$ for the reached state $s$. Harmonization
makes state identification unique across identifier sets, so
the suite is $k$-complete in a single phase.

With `prune_prefixes=True` (default), test cases that are a
proper prefix of another case are dropped; this preserves fault
detection because outputs are compared at every step.

### `TestSuite`

Fields: `cases` (tuple of `TestCase`), `method` (`"W"`,
`"Wp"`, or `"HSI"`), `extra_states`. `len(suite)` is the case
count; `suite.total_steps` is the total input-symbol count.

### `TestCase`

Fields: `inputs` and `expected` (tuples of equal length).

### `Adapter` (protocol)

`reset() -> None` returns the implementation to its initial
state; `step(symbol) -> output` applies one input.

### `MachineAdapter(machine)`

Adapter wrapping a `MealyMachine` as the implementation.

### `run_suite(suite, adapter) -> SuiteResult`

Runs every case after a reset, comparing outputs per step.
`SuiteResult.passed` is true when all cases pass;
`SuiteResult.failures` holds the failing `CaseResult` objects
(`case`, `passed`, `actual`, `first_mismatch`).

## Mutants

### `generate_mutants(machine, max_extra_states=1) -> tuple[Mutant, ...]`

Enumerates output faults (one transition emits a different
output), transfer faults (one transition moves to a different
state), and — when `max_extra_states >= 1` — extra-state faults
(one state split into two, entered by one redirected incoming
transition, diverging on one input).

### `evaluate_kill(spec, suite, mutants) -> KillReport`

Runs the suite against each mutant. `KillReport` fields:
`total`, `equivalent` (behaviorally equivalent mutants, excluded
from the denominator), `killed`, `survivors`, and the property
`kill_rate`.

## Emission and specification files

### `emit_pytest(suite, adapter_factory, spec_name="specification") -> str`

Renders a pytest module. `adapter_factory` has the form
`module:factory`; the factory takes no arguments and returns an
adapter. Symbols must be `str` or `int`.

### `load_spec(path) -> MealyMachine[str, str, str]`

Loads the JSON specification format (see `docs/theory.md` for
the format definition). Malformed files raise `SpecFormatError`.

### `dump_spec(machine, path, name="")`

Writes a string-symbol machine in the JSON specification format.

## CLI

```
mealytest check spec.json
mealytest generate spec.json --adapter module:factory [--method w|wp|hsi] [--k N] [-o out.py]
mealytest mutants spec.json [--method w|wp|hsi] [--k N]
```

`check` prints validation results and suite sizes at k=1; exit
code 1 when the specification is not testable. `generate` writes
a pytest module (stdout by default). `mutants` prints the kill
report; exit code 1 when a non-equivalent mutant survives.
Library errors exit with code 2 and a message on stderr.

## pytest plugin

The package registers a pytest plugin (entry point
`pytest11`). It is inert for tests that do not request the
`conformance_case` fixture.

### Marker `conformance(spec, k=1, method="wp")`

Marks a test for conformance parametrization. `spec` is a
`MealyMachine` or a path to a JSON specification file
(relative paths resolve against the test file's directory).
The plugin generates the suite for the specification and
parametrizes the test with one pytest item per case; item ids
have the form `case003['coin','select']`. The test receives
each case through the `conformance_case` fixture and the
implementation through a user-provided `mealytest_adapter`
fixture returning an `Adapter`.

```python
import pytest
from mealytest import Adapter, TestCase
from mealytest.pytest_plugin import assert_conformance


@pytest.mark.conformance(SPEC, k=1, method="hsi")
def test_vending(
    mealytest_adapter: Adapter[str, str],
    conformance_case: TestCase[str, str],
) -> None:
    assert_conformance(mealytest_adapter, conformance_case)
```

Marker arguments: `k` (extra-state bound, default 1) and
`method` (`"w"`, `"wp"`, or `"hsi"`, default `"wp"`).

### Options `--mealytest-k`, `--mealytest-method`

Command-line defaults for markers that do not specify `k` or
`method`. Precedence: marker argument, then command-line
option, then the built-in default ($k = 1$, Wp-method).

### `assert_conformance(adapter, case)`

Runs one case: resets the adapter, applies the inputs, and
compares outputs per step. On the first divergent step it
raises `ConformanceFailure` naming the step index, the input,
the expected and actual outputs, and the input prefix:

```
conformance divergence at step index 2: input 'refund' expected 'change', got 'none'; input prefix: ('refund', 'coin', 'refund'); case inputs: ('refund', 'coin', 'refund'); expected outputs: ('none', 'none', 'change'); actual outputs: ('none', 'none', 'none')
```

### `ConformanceFailure`

Subclass of `AssertionError`. Attributes: `case`, `actual`
(outputs up to the divergent step), `step_index`,
`input_symbol`, `expected_output`, `actual_output`, and
`input_prefix` (inputs up to and including the divergent
step).

Requesting `conformance_case` without the marker, an invalid
marker argument, or a specification that is not testable
fails collection with a `pytest.UsageError` naming the cause.

## Errors

All errors derive from `MealytestError`:

| Error | Raised when |
|---|---|
| `InvalidMachineError` | Structural machine defects. |
| `NondeterminismError` | Duplicate (state, input) transition. |
| `IncompleteMachineError` | Missing transitions; carries `.missing`. |
| `NonMinimalMachineError` | Equivalent states; carries `.groups`. |
| `UnreachableStateError` | Unreachable states; carries `.states`. |
| `SpecFormatError` | Malformed JSON specification. |
| `EmissionError` | Suite cannot be emitted as requested. |
