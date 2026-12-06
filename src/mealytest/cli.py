"""Command-line interface.

Subcommands:
  check     validate a specification (completeness, minimality,
            reachability) and report suite sizes
  generate  emit a pytest conformance suite for a specification
  mutants   generate mutants and report the suite kill rate
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import cast

from mealytest.emit import emit_pytest
from mealytest.errors import MealytestError
from mealytest.model import MealyMachine, validate
from mealytest.mutants import evaluate_kill, generate_mutants
from mealytest.spec_io import load_spec
from mealytest.suites import TestSuite, hsi_method_suite, w_method_suite, wp_method_suite


def _suite_for(
    machine: MealyMachine[str, str, str], method: str, extra_states: int
) -> TestSuite[str, str]:
    if method == "wp":
        return wp_method_suite(machine, extra_states=extra_states)
    if method == "hsi":
        return hsi_method_suite(machine, extra_states=extra_states)
    return w_method_suite(machine, extra_states=extra_states)


def _cmd_check(args: argparse.Namespace) -> int:
    spec = cast("str", args.spec)
    machine = load_spec(spec)
    report = validate(machine)
    print(f"states: {len(machine.states)}")
    print(f"inputs: {len(machine.inputs)}  outputs: {len(machine.outputs)}")
    print(f"complete: {report.complete}")
    if report.missing:
        rendered = ", ".join(f"({s!r}, {i!r})" for s, i in report.missing)
        print(f"missing transitions: {rendered}")
    print(f"minimal: {report.minimal}")
    for group in report.equivalent_groups:
        rendered = ", ".join(repr(s) for s in group)
        print(f"equivalent states: {{{rendered}}}")
    if report.unreachable:
        rendered = ", ".join(repr(s) for s in report.unreachable)
        print(f"unreachable states: {rendered}")
    print(f"strongly connected: {report.strongly_connected}")
    if not report.ok:
        print("verdict: NOT TESTABLE (fix the issues above)")
        return 1
    for method in ("w", "wp", "hsi"):
        suite = _suite_for(machine, method, 1)
        print(
            f"{method}-method suite (k=1): {len(suite)} cases, "
            f"{suite.total_steps} steps"
        )
    print("verdict: OK")
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    spec = cast("str", args.spec)
    method = cast("str", args.method)
    extra_states = cast("int", args.k)
    adapter = cast("str", args.adapter)
    output = cast("str | None", args.output)
    machine = load_spec(spec)
    suite = _suite_for(machine, method, extra_states)
    text = emit_pytest(suite, adapter, spec_name=Path(spec).stem)
    if output is None:
        sys.stdout.write(text)
    else:
        Path(output).write_text(text, encoding="utf-8")
        print(
            f"wrote {len(suite)} cases ({suite.total_steps} steps) to {output}",
            file=sys.stderr,
        )
    return 0


def _cmd_mutants(args: argparse.Namespace) -> int:
    spec = cast("str", args.spec)
    method = cast("str", args.method)
    extra_states = cast("int", args.k)
    machine = load_spec(spec)
    suite = _suite_for(machine, method, extra_states)
    mutants = generate_mutants(machine, max_extra_states=extra_states)
    report = evaluate_kill(machine, suite, mutants)
    print(f"suite: {method}-method, k={extra_states}, {len(suite)} cases")
    print(f"mutants: {report.total} ({report.equivalent} equivalent)")
    print(f"killed: {report.killed}")
    print(f"kill rate: {report.kill_rate:.4f}")
    for survivor in report.survivors:
        print(f"SURVIVOR: {survivor.description}")
    return 0 if not report.survivors else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mealytest",
        description=(
            "FSM conformance testing: k-complete test suites for "
            "Mealy machines (W/Wp/HSI methods)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="validate a specification")
    check.add_argument("spec", help="JSON specification file")
    check.set_defaults(func=_cmd_check)

    generate = sub.add_parser("generate", help="emit a pytest suite")
    generate.add_argument("spec", help="JSON specification file")
    generate.add_argument(
        "--method", choices=["w", "wp", "hsi"], default="wp", help="suite method"
    )
    generate.add_argument(
        "--k", type=int, default=1, help="extra-state bound (default 1)"
    )
    generate.add_argument(
        "--adapter",
        required=True,
        help="adapter factory reference 'module:factory'",
    )
    generate.add_argument("-o", "--output", help="output file (default: stdout)")
    generate.set_defaults(func=_cmd_generate)

    mutants = sub.add_parser("mutants", help="mutant kill-rate report")
    mutants.add_argument("spec", help="JSON specification file")
    mutants.add_argument(
        "--method", choices=["w", "wp", "hsi"], default="wp", help="suite method"
    )
    mutants.add_argument(
        "--k", type=int, default=1, help="extra-state bound (default 1)"
    )
    mutants.set_defaults(func=_cmd_mutants)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = cast("object", args.func)
    if not callable(func):  # pragma: no cover - argparse guarantees this
        parser.error("no subcommand given")
    try:
        result = func(args)
    except MealytestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return cast("int", result)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
