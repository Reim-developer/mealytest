"""Command-line interface.

Subcommands:
  check     validate a specification (completeness, minimality,
            reachability) and report suite sizes
  generate  emit a pytest conformance suite for a specification
  mutants   generate mutants and report the suite kill rate

Specifications may be Mealy, Moore, or EFSM (see
mealytest.spec_io for the JSON format).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import cast

from mealytest.abstraction import EfsmSpec, evaluate_efsm_kill, suite_for
from mealytest.emit import emit_pytest
from mealytest.errors import MealytestError
from mealytest.model import MealyMachine, MooreMachine, validate
from mealytest.mutants import evaluate_kill, generate_mutants
from mealytest.spec_io import load_any_spec
from mealytest.suites import TestSuite

AnySpec = (
    MealyMachine[str, str, str]
    | MooreMachine[str, str, str]
    | EfsmSpec[str, str, object, str]
)


def _suite_for(
    spec: AnySpec, method: str, extra_states: int
) -> TestSuite[object, str]:
    return cast(
        "TestSuite[object, str]", suite_for(spec, method, extra_states)
    )


def _spec_machine(
    spec: AnySpec,
) -> MealyMachine[str, str, str] | MooreMachine[str, str, str]:
    if isinstance(spec, EfsmSpec):
        return spec.machine
    return spec


def _cmd_check(args: argparse.Namespace) -> int:
    spec_path = cast("str", args.spec)
    spec = load_any_spec(spec_path)
    machine = _spec_machine(spec)
    if isinstance(spec, EfsmSpec):
        kind = "efsm"
    elif isinstance(spec, MooreMachine):
        kind = "moore"
    else:
        kind = "mealy"
    print(f"kind: {kind}")
    report = validate(machine)
    print(f"states: {len(machine.states)}")
    print(f"inputs: {len(machine.inputs)}  outputs: {len(machine.outputs)}")
    if isinstance(spec, EfsmSpec):
        classes = spec.partition.classes
        representatives = sum(len(cls.representatives) for cls in classes)
        print(
            f"input classes: {len(classes)} "
            f"({representatives} representatives)"
        )
        for cls in classes:
            print(f"class {cls.symbol!r}: {list(cls.representatives)!r}")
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
        suite = _suite_for(spec, method, 1)
        print(
            f"{method}-method suite (k=1): {len(suite)} cases, "
            f"{suite.total_steps} steps"
        )
    print("verdict: OK")
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    spec_path = cast("str", args.spec)
    method = cast("str", args.method)
    extra_states = cast("int", args.k)
    adapter = cast("str", args.adapter)
    output = cast("str | None", args.output)
    spec = load_any_spec(spec_path)
    suite = _suite_for(spec, method, extra_states)
    text = emit_pytest(suite, adapter, spec_name=Path(spec_path).stem)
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
    spec_path = cast("str", args.spec)
    method = cast("str", args.method)
    extra_states = cast("int", args.k)
    spec = load_any_spec(spec_path)
    suite = _suite_for(spec, method, extra_states)
    if isinstance(spec, EfsmSpec):
        mutants = generate_mutants(spec.machine, max_extra_states=extra_states)
        report = evaluate_efsm_kill(spec, suite, mutants)
    else:
        mutants = generate_mutants(spec, max_extra_states=extra_states)
        report = evaluate_kill(
            spec, cast("TestSuite[str, str]", suite), mutants
        )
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
            "Mealy and Moore machines and EFSM input abstractions "
            "(W/Wp/HSI methods)."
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
