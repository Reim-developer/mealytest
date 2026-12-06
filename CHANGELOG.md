# Changelog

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
