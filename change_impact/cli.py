"""Command line entry: impact, check, neighbors, actions."""
import argparse
import sys
from pathlib import Path

from . import report
from .checks import register_checks
from .load import load_change, load_register
from .model import InputError
from .walk import analyze


def _emit(text, out=None):
    if out:
        Path(out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)


def _has_problem(findings):
    return any(f.severity in ("warning", "error") for f in findings)


def cmd_impact(a):
    if a.max_depth < 0:
        raise InputError("--max-depth must be 0 or more")
    reg = load_register(a.data)
    change = load_change(a.change, reg)
    res = analyze(reg, change, a.max_depth, a.include_obsolete)
    _emit(report.RENDER[a.format](res), a.out)
    return 1 if _has_problem(res.findings) else 0


def cmd_check(a):
    findings = sorted(register_checks(load_register(a.data)), key=lambda f: (f.code, f.id, f.message))
    _emit(report.check_json(findings) if a.format == "json" else report.check_text(findings))
    return 1 if _has_problem(findings) else 0


def cmd_neighbors(a):
    reg = load_register(a.data)
    oid = a.id.strip()
    if oid not in reg.objects:
        raise InputError(f"unknown ID {oid}")
    _emit(report.neighbors_text(reg, oid))
    return 0


def cmd_actions(a):
    _emit(report.actions_text())
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="change_impact",
                                description="Draft an engineering change impact matrix.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("impact", help="print the impact matrix for a change file")
    pi.add_argument("--data", required=True)
    pi.add_argument("--change", required=True)
    pi.add_argument("--max-depth", type=int, default=3)
    pi.add_argument("--include-obsolete", action="store_true")
    pi.add_argument("--format", choices=["text", "csv", "json", "md"], default="text")
    pi.add_argument("--out")
    pi.set_defaults(func=cmd_impact)
    pc = sub.add_parser("check", help="check the register for broken links and gaps")
    pc.add_argument("--data", required=True)
    pc.add_argument("--format", choices=["text", "json"], default="text")
    pc.set_defaults(func=cmd_check)
    pn = sub.add_parser("neighbors", help="show links and BOM lines of one object")
    pn.add_argument("--data", required=True)
    pn.add_argument("--id", required=True)
    pn.set_defaults(func=cmd_neighbors)
    pa = sub.add_parser("actions", help="print the action table")
    pa.set_defaults(func=cmd_actions)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
