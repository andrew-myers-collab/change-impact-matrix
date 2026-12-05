"""Render results as text, CSV, JSON, or Markdown."""
import csv
import io
import json

from .actions import ACTIONS
from .model import KIND_ORDER, PERSON_LINE, PLURAL, STOCK_STATUSES

CSV_HEADER = ["depth", "id", "kind", "rev", "status", "action", "reason", "path"]
STOCK_COLS = ["item"] + list(STOCK_STATUSES) + ["disposition"]


def counts(rows, findings):
    c = {"affected": len(rows)}
    for k in KIND_ORDER:
        c[PLURAL[k]] = sum(1 for r in rows if r.kind == k)
    for sev in ("error", "warning", "info"):
        c[sev] = sum(1 for f in findings if f.severity == sev)
    return c


def summary_line(c):
    return (f"affected: {c['affected']} objects (items {c['items']}, documents {c['documents']}, "
            f"labels {c['labels']}, validations {c['validations']}, processes {c['processes']})")


def row_line(r):
    return (f"{r.id:<12} {r.kind:<11} {r.rev:<2} {r.status:<9} {r.action:<17} "
            f"via {r.path}   depth {r.depth}")


def finding_line(f):
    return f"{f.code} {f.severity:<7} {f.id:<16} {f.message}"


def _inter(c):
    return "n/a" if c.interchangeable is None else ("yes" if c.interchangeable else "no")


def _changed_line(c):
    return (f"  changed: {c.id} ({c.kind}) rev {c.from_rev or '?'} -> {c.to_rev or '?'}, "
            f"interchangeable: {_inter(c)}")


def to_text(res):
    out = [f"Change {res.change.change_id}: {res.change.title}"]
    out += [_changed_line(c) for c in res.change.changed]
    out += [f"  max depth: {res.max_depth}", "", "Impact matrix"]
    depth = None
    for r in res.rows:
        if r.depth != depth:
            depth = r.depth
            out.append(f"-- depth {depth} --")
        out.append(row_line(r))
    out += ["", "Stock of affected items"]
    if res.stock:
        out.append(f"{'item':<12} {'available':>11} {'quarantine':>11} {'wip':>11} "
                   f"{'in_transit':>11}  disposition")
        for s in res.stock:
            out.append(f"{s['item']:<12} {s['available']:>11} {s['quarantine']:>11} "
                       f"{s['wip']:>11} {s['in_transit']:>11}  {s['disposition']}")
    else:
        out.append("(none)")
    out += ["", "Findings"]
    out += [finding_line(f) for f in res.findings] or ["(none)"]
    out += ["", summary_line(counts(res.rows, res.findings)), PERSON_LINE]
    return "\n".join(out) + "\n"


def to_csv(res):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for r in res.rows:
        d = r.to_dict()
        w.writerow([d[k] for k in CSV_HEADER])
    return buf.getvalue()


def to_json(res):
    data = {"change": res.change.to_dict(),
            "rows": [r.to_dict() for r in res.rows],
            "stock": res.stock,
            "findings": [f.to_dict() for f in res.findings],
            "counts": counts(res.rows, res.findings),
            "note": PERSON_LINE}
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def _md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(v).replace("|", "\\|") for v in row) + " |" for row in rows]
    return lines


def to_md(res):
    out = [f"## Impact matrix: {res.change.change_id} {res.change.title}", ""]
    out += [f"- {_changed_line(c).strip()}" for c in res.change.changed]
    out += [f"- max depth: {res.max_depth}", ""]
    out += _md_table(CSV_HEADER, [[r.depth, r.id, r.kind, r.rev, r.status, r.action, r.reason,
                                   f"`{r.path}`"] for r in res.rows])
    out += ["", "### Stock of affected items", ""]
    out += _md_table(STOCK_COLS, [[s[k] for k in STOCK_COLS] for s in res.stock]) if res.stock \
        else ["(none)"]
    out += ["", "### Findings", ""]
    out += [f"- {f.code} {f.severity} {f.id}: {f.message}" for f in res.findings] or ["(none)"]
    out += ["", summary_line(counts(res.rows, res.findings)), "", f"*{PERSON_LINE}*"]
    return "\n".join(out) + "\n"


RENDER = {"text": to_text, "csv": to_csv, "json": to_json, "md": to_md}


def check_text(findings):
    c = counts([], findings)
    lines = [finding_line(f) for f in findings] or ["(no findings)"]
    lines.append(f"findings: {c['error']} error, {c['warning']} warning, {c['info']} info")
    return "\n".join(lines) + "\n"


def check_json(findings):
    c = counts([], findings)
    data = {"findings": [f.to_dict() for f in findings],
            "counts": {k: c[k] for k in ("error", "warning", "info")}}
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def neighbors_text(reg, oid):
    o = reg.objects[oid]
    links_in = [ln for ln in reg.links if ln.target == oid]
    links_out = [ln for ln in reg.links if ln.source == oid]
    parents = [b for b in reg.bom if b.child == oid]
    kids = [b for b in reg.bom if b.parent == oid]
    out = [f"{o.id}  {o.kind}  rev {o.rev}  {o.status}  {o.title}"]

    def section(title, lines):
        out.append(title)
        out.extend("  " + x for x in sorted(lines) or ["(none)"])

    section("links in:", [f"{ln.source} {ln.relation} {ln.target}" for ln in links_in])
    section("links out:", [f"{ln.source} {ln.relation} {ln.target}" for ln in links_out])
    section("BOM parents:", [f"{b.parent} (qty {b.qty})" for b in parents])
    section("BOM children:", [f"{b.child} (qty {b.qty})" for b in kids])
    return "\n".join(out) + "\n"


def actions_text():
    lines = [f"{'kind':<11} {'reason':<27} action"]
    lines += [f"{k:<11} {r:<27} {a}" for k, r, a in ACTIONS]
    return "\n".join(lines) + "\n"
