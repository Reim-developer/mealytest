"""mealytest: FSM conformance testing with k-complete test suites.

Generate W-method, Wp-method, and HSI-method test suites from
Mealy-machine, Moore-machine, and EFSM (input-abstraction)
specifications. A suite generated for extra-state bound k has the
completeness property: a complete deterministic implementation
with at most n + k states (n = specification state count) and a
reliable reset passes the suite if and only if it is behaviorally
equivalent to the specification. For Moore specifications the
implementation is observed through the Moore model (initial
output plus per-step outputs); for EFSM specifications,
completeness holds relative to the input abstraction under its
soundness precondition.
"""

from mealytest.abstraction import (
    AbstractionReport,
    AbstractionViolation,
    EfsmBuilder,
    EfsmSpec,
    InputClass,
    InputPartition,
    check_abstraction,
    efsm_suite,
    evaluate_efsm_kill,
    suite_for,
)
from mealytest.characterization import (
    characterization_set,
    harmonized_state_identifiers,
    partial_characterization_sets,
    state_cover,
    transition_cover,
)
from mealytest.emit import emit_pytest
from mealytest.errors import (
    EmissionError,
    IncompleteMachineError,
    InvalidMachineError,
    MealytestError,
    NondeterminismError,
    NonMinimalMachineError,
    SpecFormatError,
    UnreachableStateError,
)
from mealytest.model import (
    MachineBuilder,
    MealyMachine,
    MooreMachine,
    MooreMachineBuilder,
    MooreTransition,
    Transition,
    ValidationReport,
    distinguishing_sequence,
    equivalent,
    equivalent_state_groups,
    is_minimal,
    minimize,
    prune_unreachable,
    require_testable,
    validate,
    with_sink_state,
)
from mealytest.mutants import (
    KillReport,
    Mutant,
    MutantKind,
    evaluate_kill,
    generate_mutants,
)
from mealytest.spec_io import dump_any_spec, dump_spec, load_any_spec, load_spec
from mealytest.suites import (
    Adapter,
    CaseResult,
    MachineAdapter,
    MooreAdapter,
    MooreMachineAdapter,
    SuiteResult,
    TestCase,
    TestSuite,
    hsi_method_suite,
    run_suite,
    w_method_suite,
    wp_method_suite,
)

__version__ = "0.2.0"

__all__ = [
    "AbstractionReport",
    "AbstractionViolation",
    "Adapter",
    "CaseResult",
    "EfsmBuilder",
    "EfsmSpec",
    "EmissionError",
    "IncompleteMachineError",
    "InputClass",
    "InputPartition",
    "InvalidMachineError",
    "KillReport",
    "MachineAdapter",
    "MachineBuilder",
    "MealyMachine",
    "MealytestError",
    "MooreAdapter",
    "MooreMachine",
    "MooreMachineAdapter",
    "MooreMachineBuilder",
    "MooreTransition",
    "Mutant",
    "MutantKind",
    "NondeterminismError",
    "NonMinimalMachineError",
    "SpecFormatError",
    "SuiteResult",
    "TestCase",
    "TestSuite",
    "Transition",
    "UnreachableStateError",
    "ValidationReport",
    "__version__",
    "characterization_set",
    "check_abstraction",
    "distinguishing_sequence",
    "dump_any_spec",
    "dump_spec",
    "efsm_suite",
    "emit_pytest",
    "equivalent",
    "equivalent_state_groups",
    "evaluate_efsm_kill",
    "evaluate_kill",
    "generate_mutants",
    "harmonized_state_identifiers",
    "hsi_method_suite",
    "is_minimal",
    "load_any_spec",
    "load_spec",
    "minimize",
    "partial_characterization_sets",
    "prune_unreachable",
    "require_testable",
    "run_suite",
    "state_cover",
    "suite_for",
    "transition_cover",
    "validate",
    "w_method_suite",
    "with_sink_state",
    "wp_method_suite",
]
