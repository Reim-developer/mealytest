"""Example: JSON specification, suite generation, mutant report.

Loads examples/pin_lock.json, validates the specification,
generates W and Wp suites, and verifies the mutant kill rate.
Run: python examples/pin_lock.py
"""

from pathlib import Path

from mealytest import (
    evaluate_kill,
    generate_mutants,
    load_spec,
    validate,
    w_method_suite,
    wp_method_suite,
)


def main() -> None:
    spec_path = Path(__file__).parent / "pin_lock.json"
    spec = load_spec(spec_path)
    report = validate(spec)
    print(f"states: {len(spec.states)}, testable: {report.ok}")
    assert report.ok

    w_suite = w_method_suite(spec, extra_states=1)
    wp_suite = wp_method_suite(spec, extra_states=1)
    print(f"W suite (k=1): {len(w_suite)} cases, {w_suite.total_steps} steps")
    print(f"Wp suite (k=1): {len(wp_suite)} cases, {wp_suite.total_steps} steps")

    mutants = generate_mutants(spec, max_extra_states=1)
    kill = evaluate_kill(spec, wp_suite, mutants)
    print(
        f"mutants: {kill.total}, equivalent: {kill.equivalent}, "
        f"killed: {kill.killed}, kill rate: {kill.kill_rate:.4f}"
    )
    assert kill.kill_rate == 1.0
    print("pin_lock example: OK")


if __name__ == "__main__":
    main()
