"""Moore machine example: a traffic-light controller.

The controller is a Moore machine: its output (the lamp shown)
depends only on its state. mealytest generates a k-complete
suite for it; every case checks the initial output (the lamp
shown after reset) and then the lamp after each input. The
mutant engine confirms the suite kills every mutant in the
fault domain, including wrong-initial-output mutants.

Run: uv run python examples/moore_traffic_light.py
"""

from mealytest import (
    MooreMachine,
    MooreMachineAdapter,
    MooreMachineBuilder,
    evaluate_kill,
    generate_mutants,
    hsi_method_suite,
    run_suite,
    validate,
)

builder: MooreMachineBuilder[str, str, str] = MooreMachineBuilder("green", "green")
builder.add_state("yellow", "yellow")
builder.add_state("red", "red")
builder.add_transition("green", "tick", "yellow")
builder.add_transition("green", "hold", "green")
builder.add_transition("yellow", "tick", "red")
builder.add_transition("yellow", "hold", "yellow")
builder.add_transition("red", "tick", "green")
builder.add_transition("red", "hold", "red")
spec: MooreMachine[str, str, str] = builder.build()

report = validate(spec)
print(f"complete={report.complete} minimal={report.minimal} ok={report.ok}")
assert report.ok

print("observation of tick,tick,hold:", spec.observe(("tick", "tick", "hold")))

suite = hsi_method_suite(spec, extra_states=1)
print(f"HSI suite (k=1): {len(suite)} cases, {suite.total_steps} steps")
print(f"initial output checked on every case: {suite.cases[0].initial_expected!r}")

result = run_suite(suite, MooreMachineAdapter(spec))
print(f"specification passes its own suite: {result.passed}")
assert result.passed

mutants = generate_mutants(spec, max_extra_states=1)
kill = evaluate_kill(spec, suite, mutants)
print(
    f"mutants: {kill.total} ({kill.equivalent} equivalent), "
    f"killed: {kill.killed}, kill rate: {kill.kill_rate:.4f}"
)
assert kill.kill_rate == 1.0
print("OK")
