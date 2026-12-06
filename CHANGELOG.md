# Changelog

## 0.3.0

### Added

- Moore machine support: `MooreMachine` and `MooreMachineBuilder`
  (output as a function of state), conversion to the Mealy form
  (`to_mealy`), and Moore-aware `validate`, `require_testable`,
  `minimize`, `prune_unreachable`, `with_sink_state`,
  `equivalent`, and `distinguishing_sequence` (states with
  different outputs are distinguished by the empty sequence).
  Suite generators accept Moore specifications: every case
  checks the initial output after reset, and the Mealy part is
  generated for the minimized converted machine at bound
  $k' = k + n - n'$, which decides Moore conformance for
  implementations with at most $n + k$ states observed through
  the Moore model (initial output plus per-step outputs). The
  minimization step is required: the converted machine of a
  minimal Moore machine need not be minimal (regression 003).
  `MooreAdapter` and `MooreMachineAdapter` provide the adapter
  contract; initial-output divergences report
  `first_mismatch == -1` in `run_suite` and a distinct
  `ConformanceFailure` message in the pytest plugin.
- Moore mutant engine: state-output faults (including
  wrong-initial-output mutants), transfer faults, and
  extra-state splits diverging in output or transfer.
  `evaluate_kill` accepts Moore specifications. Verified by
  mutant kill (1.0 on the Moore corpus at k=0 and k=1) and
  exhaustive brute-force verdict agreement over the Moore fault
  domain (93,824 implementations for the two-state k=1 case).
- EFSM input abstraction: `InputPartition`/`InputClass`
  (abstract symbols with concrete representatives),
  `EfsmSpec`/`EfsmBuilder`, `efsm_suite` (k-complete abstract
  suite concretized with canonical representatives), and
  `suite_for` dispatching over Mealy, Moore, and EFSM
  specifications. Completeness holds relative to the
  abstraction under the soundness precondition (behavior
  uniform within each class), stated formally in
  `docs/theory.md`. `check_abstraction` probes the precondition
  by sampling representatives over transition-cover prefixes
  and characterization suffixes, catching output and transfer
  non-uniformity; `evaluate_efsm_kill` reports kill rates
  through the concretized suite. Verified by abstract mutant
  kill (1.0 at k=0 and k=1) and exhaustive brute-force verdict
  agreement over the abstract machine (46,912 implementations).
- JSON specification format: optional `kind` field (`"mealy"`
  default, `"moore"`, `"efsm"`). Moore files carry
  `state_outputs`; EFSM files carry a `partition` of abstract
  symbols to JSON-scalar representatives. `load_any_spec` and
  `dump_any_spec` handle all kinds; `load_spec` rejects
  non-Mealy files with a directing error. The CLI `check`,
  `generate`, and `mutants` subcommands and the pytest plugin
  marker accept all three kinds; `emit_pytest` emits
  initial-output assertions for Moore suites.
- Examples: `examples/moore_traffic_light.py` and
  `examples/efsm_pin_lock.py` (the latter includes a
  deliberately unsound implementation the abstraction probe
  catches).
- A CLI import-boundary test: importing `mealytest` and using
  the core API must not import `mealytest.cli`. The library
  needs no CLI; the CLI remains a separate entry point over
  the same package.

### Changed

- `TestCase` gains `initial_expected` (default `None`) and
  `TestSuite` gains `spec_kind` (default `"mealy"`);
  `CaseResult` gains `initial_actual`. Mealy behavior is
  unchanged.
- `Mutant` gains `initial_output` and `MutantKind` gains
  `STATE_OUTPUT` for Moore state-output faults.

## 0.2.0

### Added

- pytest plugin (entry point `pytest11`): the `conformance`
  marker generates a k-complete suite for a specification (a
  `MealyMachine` or a JSON spec path) and parametrizes the
  marked test with one pytest item per case, received through
  the `conformance_case` fixture; the implementation is
  supplied through a user-defined `mealytest_adapter` fixture.
  Options `--mealytest-k` and `--mealytest-method` set defaults
  (marker arguments take precedence). `assert_conformance`
  raises `ConformanceFailure` naming the first divergent step,
  its input, the expected and actual outputs, and the input
  prefix. The plugin is inert for tests that do not request
  `conformance_case`.
- HSI-method suite generation (`hsi_method_suite`) with
  harmonized state identifiers
  (`harmonized_state_identifiers`): identifier sets that
  pairwise share a distinguishing sequence, making state
  identification unique across identifier sets. Verified by
  mutant kill (1.0 on the corpus at k=0 and k=1) and exhaustive
  brute-force verdict agreement on small machines.
- CLI `--method hsi` for `generate` and `mutants`; `check`
  reports HSI suite sizes.
- Example project `examples/pytest_plugin/`.
- Mathematical notation in the documentation uses LaTeX
  (GitHub MathJax subset).

### Fixed

- `partial_characterization_sets` computed each $W_s$
  independently, which can break harmonization (distinct
  states with no distinguishing sequence in $W_s \cap W_t$)
  and voids the Wp state-identification argument. $W_s$ is
  now the subset of the global characterization set $W$
  distinguishing $s$ from at least one other state, so the
  family is harmonized by construction (regression 002).
  Wp suites grow where the independent construction had
  produced smaller, non-harmonized identifiers; HSI
  identifiers are a harmonization-preserving reduction of
  $W_s$ and remain no larger.

## 0.1.0

Initial release.

### Added

- Typed Mealy-machine model (`MealyMachine`, `Transition`,
  `MachineBuilder`) generic over state, input, and output symbol
  types, with structural validation at construction.
- Validation and repair utilities: `validate`, `require_testable`,
  `minimize`, `prune_unreachable`, `with_sink_state`,
  `equivalent`, `distinguishing_sequence`.
- Characterization sets (`characterization_set`,
  `partial_characterization_sets`), state cover, and transition
  cover.
- W-method and Wp-method k-complete suite generation
  (`w_method_suite`, `wp_method_suite`) with prefix pruning, and
  suite execution against reset/step adapters (`run_suite`,
  `MachineAdapter`).
- Mutant engine (`generate_mutants`, `evaluate_kill`): output,
  transfer, and extra-state faults with kill-rate reporting.
- Pytest emission (`emit_pytest`) and the JSON specification
  format (`load_spec`, `dump_spec`).
- CLI: `mealytest check`, `mealytest generate`,
  `mealytest mutants`.
- Verification corpus with exhaustive brute-force completeness
  cross-checks on small machines.

### Fixed

- Single-state specifications produced empty characterization
  sets and empty suites; the characterization set is now {ε}
  (regression 001).
