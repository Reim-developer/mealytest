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

### `MooreTransition(source, input, target)`

Frozen dataclass. One Moore transition: in `source` on `input`,
move to `target`. The output is a function of the state entered.

### `MooreMachine(states, initial, inputs, outputs, transitions, state_outputs)`

Frozen dataclass. A Moore machine: the output function maps
states to outputs. `state_outputs` is a tuple of
`(state, output)` pairs, one per state. Construction validates:
non-empty state set and alphabets, initial state in the state
set, transition endpoints and inputs within the declared sets,
determinism, and exactly one output per state within the output
alphabet.

Methods:

| Method | Description |
|---|---|
| `output_of(state)` | The output of a state. |
| `initial_output` | Property: the output observed after reset. |
| `step(state, symbol)` | Apply one input; return `(next_state, output of next_state)`. |
| `run(sequence, start=None)` | Per-step outputs (one per input): the converted Mealy behavior. |
| `observe(sequence, start=None)` | The Moore observation: starting state's output followed by `run(...)`. |
| `state_after(sequence, start=None)` | State reached by an input sequence. |
| `transition(state, symbol)` | The `MooreTransition` or `None`. |
| `is_complete()`, `missing_transitions()`, `reachable_states()`, `unreachable_states()`, `is_strongly_connected()` | As for `MealyMachine`. |
| `to_mealy()` | The converted Mealy machine: $\lambda'(s, a) = \lambda(\delta(s, a))$. The converted machine of a minimal Moore machine need not be minimal. |

### `MooreMachineBuilder(initial, initial_output)`

Incremental builder. `add_state(state, output)` declares a
state and its output; `add_transition(source, symbol, target)`
adds a transition; `build()` returns the machine. A transition
endpoint without a declared output fails construction with the
state named.

## Validation and repair

The functions in this section accept both `MealyMachine` and
`MooreMachine` specifications. For Moore machines, minimality
and equivalence use Moore state equivalence: outputs agree and
converted-Mealy behaviors agree.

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
defines unspecified behavior explicitly as sink entry. For a
Moore machine, `sink_output` is the sink state's output.

### `is_minimal(machine)`, `equivalent_state_groups(machine)`

Minimality check and the equivalent-state groups.

### `equivalent(a, b) -> bool`

Behavioral equivalence of two complete machines over the same
alphabets, decided by product-machine exploration. Two Moore
machines are equivalent when their initial outputs agree and
their converted Mealy machines are equivalent. Comparing a
Mealy machine with a Moore machine raises `InvalidMachineError`.

### `distinguishing_sequence(machine, first, second)`

Shortest input sequence whose outputs differ between the two
states, or `None` when the states are equivalent. For Moore
machines, states with different outputs are distinguished by
the empty sequence.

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

All three generators accept a `MooreMachine`. The Moore suite
attaches the initial-output check to every case and generates
the Mealy part for the minimized converted machine at bound
$k' = k + n - n'$ ($n'$ = minimized state count), which decides
Moore conformance for implementations with at most $n + k$
states observed through the Moore model (see
`docs/theory.md`).

### `suite_for(spec, method="wp", extra_states=0, *, prune_prefixes=True) -> TestSuite`

Generate a suite by method name (`"w"`, `"wp"`, or `"hsi"`)
for a `MealyMachine`, `MooreMachine`, or `EfsmSpec`. Unknown
methods raise `ValueError`.

With `prune_prefixes=True` (default), test cases that are a
proper prefix of another case are dropped; this preserves fault
detection because outputs are compared at every step.

### `TestSuite`

Fields: `cases` (tuple of `TestCase`), `method` (`"W"`,
`"Wp"`, or `"HSI"`), `extra_states`, and `spec_kind`
(`"mealy"`, `"moore"`, or `"efsm"`). `len(suite)` is the case
count; `suite.total_steps` is the total input-symbol count.

### `TestCase`

Fields: `inputs` and `expected` (tuples of equal length), and
`initial_expected`: the expected initial output for Moore
cases, or `None` (the default) for Mealy cases, which perform
no initial-output check.

### `Adapter` (protocol)

`reset() -> None` returns the implementation to its initial
state; `step(symbol) -> output` applies one input.

### `MooreAdapter` (protocol)

An `Adapter` that also provides `initial_output() -> output`:
the output observed after reset, before any input. Suites
generated from Moore specifications require it; running such a
suite against an adapter without `initial_output()` raises
`TypeError`.

### `MachineAdapter(machine)`

Adapter wrapping a `MealyMachine` as the implementation.

### `MooreMachineAdapter(machine)`

Adapter wrapping a `MooreMachine` as the implementation,
observed through the Moore model.

### `run_suite(suite, adapter) -> SuiteResult`

Runs every case after a reset, comparing outputs per step.
Cases with `initial_expected` set first check
`adapter.initial_output()`. `SuiteResult.passed` is true when
all cases pass; `SuiteResult.failures` holds the failing
`CaseResult` objects (`case`, `passed`, `actual`,
`first_mismatch`, `initial_actual`). `first_mismatch` is the
first divergent step index, `-1` for an initial-output
divergence, or `None` when the case passed; steps are executed
even after an initial divergence so `actual` is complete.

## Mutants

### `generate_mutants(machine, max_extra_states=1) -> tuple[Mutant, ...]`

Enumerates output faults (one transition emits a different
output), transfer faults (one transition moves to a different
state), and — when `max_extra_states >= 1` — extra-state faults
(one state split into two, entered by one redirected incoming
transition, diverging on one input).

For a `MooreMachine`, output faults are state-output faults
(`MutantKind.STATE_OUTPUT`: one state's output changes; on the
initial state this is a wrong initial output), transfer faults
are as above, and extra-state splits diverge either in the
split state's output or in one of its transfers. Moore mutants
store their converted Mealy machine in `Mutant.machine` and
their initial output in `Mutant.initial_output`.

### `evaluate_kill(spec, suite, mutants) -> KillReport`

Runs the suite against each mutant. `KillReport` fields:
`total`, `equivalent` (behaviorally equivalent mutants, excluded
from the denominator), `killed`, `survivors`, and the property
`kill_rate`. For a Moore specification, equivalence also
requires the mutant's initial output to match; mutants without
an initial output raise `ValueError`.

## EFSM input abstraction

### `InputClass(symbol, representatives)`

One abstract input class: an abstract symbol and a non-empty
tuple of concrete representatives sampled from the class. The
first representative is canonical (`representative` property)
and is used for concretization.

### `InputPartition(classes)`

A finite partition of the concrete input domain. Construction
validates: at least one class, distinct abstract symbols, and
pairwise disjoint representative sets. Methods:
`symbols() -> frozenset` (the abstract alphabet),
`representative(symbol)`, `representatives(symbol)`,
`concretize(sequence)` (replace each abstract symbol by its
canonical representative), and `classify(concrete)` (the class
of a concrete input by representative membership, or `None`).

### `EfsmSpec(partition, machine, classifier=None)`

An EFSM specification: an abstract `MealyMachine` over the
partition symbols (construction requires the machine inputs to
equal the partition symbols) and an optional `classifier`
mapping arbitrary concrete inputs to abstract symbols. Methods:
`classify(concrete)` (classifier if supplied, else
representative membership; unknown inputs raise
`InvalidMachineError`), `concretize_case(case)`, and
`wrap_adapter(inner)` (adapt an abstract adapter to concrete
inputs by classifying before stepping).

### `EfsmBuilder(initial, partition)`

Incremental builder: `add_state(state)`,
`add_transition(source, symbol, target, output)`,
`with_classifier(classifier)`, and `build()`.

### `efsm_suite(spec, extra_states=0, method="wp", *, prune_prefixes=True) -> TestSuite`

Generate a $k$-complete abstract suite and concretize it.
Completeness for concrete implementations holds under the
soundness precondition: behavior uniform within each class
(see `docs/theory.md`). The suite's `spec_kind` is `"efsm"`.

### `check_abstraction(spec, adapter, *, samples=None) -> AbstractionReport`

Probe abstraction soundness by sampling representatives. For
every transition-cover prefix of the abstract machine
(concretized canonically), every class with at least two
sampled representatives, and every characterization-set
suffix, the probe compares each representative's observed
outputs against the canonical representative's. `samples` adds
further representatives per class. `AbstractionReport` fields:
`violations` (tuple of `AbstractionViolation`: `symbol`,
`prefix`, `canonical`, `representative`, `suffix`,
`canonical_outputs`, `representative_outputs`), `probed`
(classes with at least two sampled representatives),
`unprobed` (single-representative classes), and the property
`uniform` (no violations observed). The probe is sampling
evidence, not a proof of soundness.

### `evaluate_efsm_kill(spec, suite, mutants) -> KillReport`

Kill-rate evaluation for an EFSM specification. `mutants` are
mutants of the abstract machine; each is executed through the
concretized suite via a classifying adapter, and mutants
equivalent to the abstract specification are excluded from the
denominator.

## Emission and specification files

### `emit_pytest(suite, adapter_factory, spec_name="specification") -> str`

Renders a pytest module. `adapter_factory` has the form
`module:factory`; the factory takes no arguments and returns an
adapter. Suites from Moore specifications additionally require
the adapter to provide `initial_output()`, which the emitted
module asserts after every reset. Symbols must be `str` or
`int` (for EFSM suites, the canonical representatives).

### `load_spec(path) -> MealyMachine[str, str, str]`

Loads a Mealy JSON specification file (see `docs/theory.md`
for the format definition). Moore and EFSM files raise
`SpecFormatError` directing the caller to `load_any_spec`;
malformed files raise `SpecFormatError`.

### `load_any_spec(path)`

Loads a specification of any kind (`"mealy"`, `"moore"`, or
`"efsm"`), returning a `MealyMachine`, `MooreMachine`, or
`EfsmSpec` with string symbols (EFSM representatives keep their
JSON scalar types).

### `dump_spec(machine, path, name="")`

Writes a string-symbol Mealy machine in the JSON specification
format.

### `dump_any_spec(spec, path, name="")`

Writes a specification of any kind. EFSM representatives must
be JSON scalars (strings, finite numbers, booleans, or null);
non-scalar representatives raise `SpecFormatError`.

## CLI

```
mealytest check spec.json
mealytest generate spec.json --adapter module:factory [--method w|wp|hsi] [--k N] [-o out.py]
mealytest mutants spec.json [--method w|wp|hsi] [--k N]
```

`check` prints the specification kind, validation results, and
suite sizes at k=1 (for EFSM specifications, also the input
classes and representatives); exit code 1 when the
specification is not testable. `generate` writes a pytest
module (stdout by default). `mutants` prints the kill report;
exit code 1 when a non-equivalent mutant survives. Library
errors exit with code 2 and a message on stderr. All three
subcommands accept Mealy, Moore, and EFSM specification files.

## pytest plugin

The package registers a pytest plugin (entry point
`pytest11`). It is inert for tests that do not request the
`conformance_case` fixture.

### Marker `conformance(spec, k=1, method="wp")`

Marks a test for conformance parametrization. `spec` is a
`MealyMachine`, a `MooreMachine`, an `EfsmSpec`, or a path to a
JSON specification file of any kind (relative paths resolve
against the test file's directory). The plugin generates the
suite for the specification and parametrizes the test with one
pytest item per case; item ids have the form
`case003['coin','select']`. The test receives each case through
the `conformance_case` fixture and the implementation through a
user-provided `mealytest_adapter` fixture returning an
`Adapter` (a `MooreAdapter` for Moore specifications).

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
compares outputs per step. Moore cases first check
`adapter.initial_output()`; an adapter without that method
raises `TypeError`. On the first divergent step it raises
`ConformanceFailure` naming the step index, the input, the
expected and actual outputs, and the input prefix:

```
conformance divergence at step index 2: input 'refund' expected 'change', got 'none'; input prefix: ('refund', 'coin', 'refund'); case inputs: ('refund', 'coin', 'refund'); expected outputs: ('none', 'none', 'change'); actual outputs: ('none', 'none', 'none')
```

An initial-output divergence is reported distinctly:

```
conformance divergence at initial output: expected 'green', got 'purple'; case inputs: ('tick',); expected outputs: ('yellow',)
```

### `ConformanceFailure`

Subclass of `AssertionError`. Attributes: `case`, `actual`
(outputs up to the divergent step), `step_index`,
`input_symbol`, `expected_output`, `actual_output`,
`input_prefix` (inputs up to and including the divergent
step), and `initial_actual`. For an initial-output divergence,
`step_index` is `-1`, `input_symbol` is `None`, and
`input_prefix` is empty.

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
