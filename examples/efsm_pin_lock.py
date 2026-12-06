"""EFSM input-abstraction example: a data-aware PIN lock.

Concrete inputs carry data: ("pin", value) enters a PIN and
("lock", "") presses the lock button. The input partition maps
PIN values to abstract classes (correct / wrong / empty); the
abstract machine models behavior per class. mealytest generates
a k-complete abstract suite and concretizes it with canonical
representatives.

Completeness holds relative to the abstraction: the concrete
system must behave uniformly within each class. The example
probes that precondition with check_abstraction, including a
deliberately unsound implementation (a backdoor PIN inside the
"wrong" class) that the probe catches.

Run: uv run python examples/efsm_pin_lock.py
"""

from mealytest import (
    EfsmBuilder,
    InputClass,
    InputPartition,
    check_abstraction,
    efsm_suite,
    evaluate_efsm_kill,
    generate_mutants,
    run_suite,
)

CORRECT_PIN = "1234"
Concrete = tuple[str, str]

partition: InputPartition[str, Concrete] = InputPartition(
    classes=(
        InputClass(symbol="correct", representatives=(("pin", CORRECT_PIN),)),
        InputClass(
            symbol="wrong",
            representatives=(("pin", "0000"), ("pin", "9999"), ("pin", "abcd")),
        ),
        InputClass(symbol="empty", representatives=(("pin", ""),)),
        InputClass(symbol="lock", representatives=(("lock", ""),)),
    )
)


def classify(concrete: Concrete) -> str:
    kind, value = concrete
    if kind == "lock":
        return "lock"
    if value == CORRECT_PIN:
        return "correct"
    if value == "":
        return "empty"
    return "wrong"


builder: EfsmBuilder[str, str, Concrete, str] = EfsmBuilder("try0", partition)
builder.with_classifier(classify)
for state in ("try0", "try1", "try2"):
    builder.add_transition(state, "correct", "open", "granted")
    builder.add_transition(state, "lock", "try0", "ok")
builder.add_transition("try0", "wrong", "try1", "denied")
builder.add_transition("try0", "empty", "try1", "denied")
builder.add_transition("try1", "wrong", "try2", "denied")
builder.add_transition("try1", "empty", "try2", "denied")
builder.add_transition("try2", "wrong", "blocked", "locked_out")
builder.add_transition("try2", "empty", "blocked", "locked_out")
for symbol in ("correct", "wrong", "empty"):
    builder.add_transition("open", symbol, "open", "ok")
    builder.add_transition("blocked", symbol, "blocked", "locked_out")
builder.add_transition("open", "lock", "try0", "ok")
builder.add_transition("blocked", "lock", "try0", "ok")
spec = builder.build()


class PinLock:
    """Data-aware PIN lock implementation."""

    def __init__(self, backdoor: str | None = None) -> None:
        self._backdoor = backdoor
        self._state = "try0"

    def reset(self) -> None:
        self._state = "try0"

    def step(self, symbol: Concrete) -> str:
        kind, value = symbol
        if kind == "lock":
            self._state = "try0"
            return "ok"
        if self._state == "open":
            return "ok"
        if self._state == "blocked":
            return "locked_out"
        if value == CORRECT_PIN or value == self._backdoor:
            self._state = "open"
            return "granted"
        nxt = {"try0": "try1", "try1": "try2", "try2": "blocked"}
        self._state = nxt[self._state]
        return "locked_out" if self._state == "blocked" else "denied"


suite = efsm_suite(spec, extra_states=1, method="hsi")
print(f"concretized HSI suite (k=1): {len(suite)} cases, {suite.total_steps} steps")

report = check_abstraction(spec, PinLock())
print(
    f"abstraction probe on the sound implementation: "
    f"uniform={report.uniform}, probed={report.probed}, "
    f"unprobed={report.unprobed}"
)
assert report.uniform

result = run_suite(suite, PinLock())
print(f"sound implementation passes: {result.passed}")
assert result.passed

mutants = generate_mutants(spec.machine, max_extra_states=1)
kill = evaluate_efsm_kill(spec, suite, mutants)
print(
    f"abstract mutants: {kill.total} ({kill.equivalent} equivalent), "
    f"killed: {kill.killed}, kill rate: {kill.kill_rate:.4f}"
)
assert kill.kill_rate == 1.0

# Deliberately unsound: PIN "9999" is a backdoor inside the
# "wrong" class. The probe must catch the non-uniformity.
unsound = check_abstraction(spec, PinLock(backdoor="9999"))
print(
    f"abstraction probe on the backdoor implementation: "
    f"uniform={unsound.uniform}, violations={len(unsound.violations)}"
)
assert not unsound.uniform
first = unsound.violations[0]
print(
    f"first violation: class {first.symbol!r}, representative "
    f"{first.representative!r} outputs {first.representative_outputs!r} "
    f"vs canonical {first.canonical_outputs!r}"
)
print("OK")
