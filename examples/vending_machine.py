"""Example: conformance-test a vending controller.

Builds a specification, generates a k-complete suite (k = 1),
verifies a correct implementation passes, and verifies that a
faulty implementation (refund after payment returns no change)
is caught. Run: python examples/vending_machine.py
"""

from mealytest import (
    MachineBuilder,
    run_suite,
    wp_method_suite,
)


class VendingController:
    """Hand-written implementation under test."""

    def __init__(self, faulty: bool = False) -> None:
        self._faulty = faulty
        self._state = "idle"

    def reset(self) -> None:
        self._state = "idle"

    def step(self, symbol: str) -> str:
        table: dict[tuple[str, str], tuple[str, str]] = {
            ("idle", "coin"): ("paid", "none"),
            ("idle", "select"): ("idle", "none"),
            ("idle", "refund"): ("idle", "none"),
            ("paid", "coin"): ("paid", "none"),
            ("paid", "select"): ("idle", "vend"),
            ("paid", "refund"): ("idle", "change"),
        }
        if self._faulty:
            # Fault: refund after payment returns no change.
            table[("paid", "refund")] = ("idle", "none")
        self._state, output = table[(self._state, symbol)]
        return output


def main() -> None:
    builder: MachineBuilder[str, str, str] = MachineBuilder("idle")
    builder.add_transition("idle", "coin", "paid", "none")
    builder.add_transition("idle", "select", "idle", "none")
    builder.add_transition("idle", "refund", "idle", "none")
    builder.add_transition("paid", "coin", "paid", "none")
    builder.add_transition("paid", "select", "idle", "vend")
    builder.add_transition("paid", "refund", "idle", "change")
    spec = builder.build()

    suite = wp_method_suite(spec, extra_states=1)
    print(f"suite: {len(suite)} cases, {suite.total_steps} steps (k=1)")

    correct = run_suite(suite, VendingController())
    print(f"correct implementation: {'PASS' if correct.passed else 'FAIL'}")
    assert correct.passed

    faulty = run_suite(suite, VendingController(faulty=True))
    print(f"faulty implementation: {'PASS' if faulty.passed else 'FAIL'}")
    assert not faulty.passed
    first = faulty.failures[0]
    print(
        f"first failing case: inputs={first.case.inputs} "
        f"expected={first.case.expected} actual={first.actual}"
    )
    print("vending_machine example: OK")


if __name__ == "__main__":
    main()
