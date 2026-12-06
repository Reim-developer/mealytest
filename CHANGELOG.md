# Changelog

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
