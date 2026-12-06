"""Verification corpus: specification machines used across tests."""

from __future__ import annotations

import random

from mealytest import MachineBuilder, MealyMachine, is_minimal


def vending_machine() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("idle")
    builder.add_transition("idle", "coin", "paid", "none")
    builder.add_transition("idle", "select", "idle", "none")
    builder.add_transition("idle", "refund", "idle", "none")
    builder.add_transition("paid", "coin", "paid", "none")
    builder.add_transition("paid", "select", "idle", "vend")
    builder.add_transition("paid", "refund", "idle", "change")
    return builder.build()


def pin_lock() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("try0")
    # try0: no failed attempts
    builder.add_transition("try0", "correct", "open", "granted")
    builder.add_transition("try0", "wrong", "try1", "denied")
    builder.add_transition("try0", "lock", "try0", "ok")
    # try1: one failed attempt
    builder.add_transition("try1", "correct", "open", "granted")
    builder.add_transition("try1", "wrong", "try2", "denied")
    builder.add_transition("try1", "lock", "try0", "ok")
    # try2: two failed attempts
    builder.add_transition("try2", "correct", "open", "granted")
    builder.add_transition("try2", "wrong", "blocked", "locked_out")
    builder.add_transition("try2", "lock", "try0", "ok")
    # open
    builder.add_transition("open", "correct", "open", "ok")
    builder.add_transition("open", "wrong", "open", "ok")
    builder.add_transition("open", "lock", "try0", "ok")
    # blocked: only the lock/reset input recovers
    builder.add_transition("blocked", "correct", "blocked", "locked_out")
    builder.add_transition("blocked", "wrong", "blocked", "locked_out")
    builder.add_transition("blocked", "lock", "try0", "ok")
    return builder.build()


def protocol_machine() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("closed")
    rows: list[tuple[str, str, str, str]] = [
        ("closed", "connect", "connecting", "syn"),
        ("closed", "ack", "closed", "error"),
        ("closed", "data", "closed", "error"),
        ("closed", "close", "closed", "none"),
        ("closed", "timeout", "closed", "none"),
        ("connecting", "connect", "connecting", "none"),
        ("connecting", "ack", "open", "none"),
        ("connecting", "data", "connecting", "error"),
        ("connecting", "close", "closed", "fin"),
        ("connecting", "timeout", "closed", "error"),
        ("open", "connect", "open", "none"),
        ("open", "ack", "open", "none"),
        ("open", "data", "open", "data_out"),
        ("open", "close", "closing", "fin"),
        ("open", "timeout", "open", "none"),
        ("closing", "connect", "closing", "error"),
        ("closing", "ack", "closed", "none"),
        ("closing", "data", "closing", "error"),
        ("closing", "close", "closing", "none"),
        ("closing", "timeout", "closed", "none"),
    ]
    for source, symbol, target, output in rows:
        builder.add_transition(source, symbol, target, output)
    return builder.build()


def tiny_two() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("A")
    builder.add_transition("A", "x", "B", "1")
    builder.add_transition("A", "y", "A", "0")
    builder.add_transition("B", "x", "A", "0")
    builder.add_transition("B", "y", "B", "1")
    return builder.build()


def tiny_three() -> MealyMachine[str, str, str]:
    builder: MachineBuilder[str, str, str] = MachineBuilder("A")
    builder.add_transition("A", "x", "B", "0")
    builder.add_transition("A", "y", "C", "1")
    builder.add_transition("B", "x", "C", "1")
    builder.add_transition("B", "y", "A", "0")
    builder.add_transition("C", "x", "A", "1")
    builder.add_transition("C", "y", "B", "0")
    return builder.build()


def random_machine(
    seed: int, n_states: int, n_inputs: int, n_outputs: int
) -> MealyMachine[int, int, int]:
    """Seeded random minimal, fully reachable machine.

    Retries with derived seeds until the machine is minimal and
    every state is reachable; deterministic for a given seed.
    """
    attempt = 0
    while True:
        rng = random.Random(seed * 100003 + attempt)
        builder: MachineBuilder[int, int, int] = MachineBuilder(0)
        for state in range(n_states):
            for symbol in range(n_inputs):
                builder.add_transition(
                    state,
                    symbol,
                    rng.randrange(n_states),
                    rng.randrange(n_outputs),
                )
        machine = builder.build()
        if not machine.unreachable_states() and is_minimal(machine):
            return machine
        attempt += 1


def corpus_machines() -> tuple[MealyMachine[str, str, str], ...]:
    return (vending_machine(), pin_lock(), protocol_machine(), tiny_two(), tiny_three())
