"""Where-used walk, link walk, stock summary, and the full impact analysis."""
from collections import deque
from decimal import Decimal

from .actions import action_for
from .checks import canon_cycle, cycle_finding, gap_findings, register_checks
from .model import DISPOSITION, KIND_ORDER, STOCK_STATUSES, Finding, Result, Row


def _skip(reg, oid, include_obsolete, obsolete):
    """Return True (and note the ID) for an obsolete object that must not be a row."""
    if reg.objects[oid].status == "obsolete" and not include_obsolete:
        obsolete.add(oid)
        return True
    return False


def where_used(reg, changed, include_obsolete=False, obsolete=None):
    """Walk BOM lines upward from changed items. Return ({id: (levels, path, reason)}, findings)."""
    obsolete = set() if obsolete is None else obsolete
    best, findings = {}, []
    for c in sorted(changed, key=lambda c: c.id):
        if c.kind != "item":
            continue
        reason = "where-used-interchangeable" if c.interchangeable else "where-used"
        queue, seen = deque([[c.id]]), {c.id}
        while queue:
            chain = queue.popleft()
            for p in reg.parents.get(chain[-1], ()):
                if p in chain:
                    findings.append(cycle_finding(canon_cycle(chain[chain.index(p):])))
                    continue
                if p in seen:
                    continue
                seen.add(p)
                if _skip(reg, p, include_obsolete, obsolete):
                    continue
                new = chain + [p]
                cand = (len(new), " <bom- ".join(new), reason)
                if p not in best or cand[:2] < best[p][:2]:
                    best[p] = cand
                if not c.interchangeable:
                    queue.append(new)
    return best, findings


def link_walk(reg, start, seed_ids, max_depth=3, include_obsolete=False, obsolete=None):
    """Breadth-first walk over incoming links. start: {id: (depth 0, path, reason)}."""
    obsolete = set() if obsolete is None else obsolete
    reached = dict(start)
    frontier, depth = sorted(start), 0
    while frontier and depth < max_depth:
        depth += 1
        cands = {}
        for t in frontier:
            for ln in reg.incoming.get(t, ()):
                # 'references' runs only from a changed document to the documents that cite it.
                if ln.relation == "references" and t not in seed_ids:
                    continue
                s = ln.source
                if s in reached or _skip(reg, s, include_obsolete, obsolete):
                    continue
                path = f"{reached[t][1]} <{ln.relation}- {s}"
                if s not in cands or path < cands[s][1]:
                    cands[s] = (depth, path, ln.relation)
        reached.update(cands)
        frontier = sorted(cands)
    return reached


def stock_summary(reg, rows):
    items = {r.id for r in rows if r.kind == "item"}
    sums = {}
    for s in reg.stock:
        if s.item in items:
            sums.setdefault(s.item, {k: Decimal(0) for k in STOCK_STATUSES})[s.stock_status] += s.qty
    out = []
    for item in sorted(sums):
        entry = {"item": item, "disposition": DISPOSITION}
        entry.update({k: f"{v.normalize():f}" for k, v in sums[item].items()})
        out.append(entry)
    return out


def analyze(reg, change, max_depth=3, include_obsolete=False):
    findings = list(register_checks(reg))
    for c in change.changed:
        rev = reg.objects[c.id].rev
        if c.from_rev and c.from_rev != rev:
            findings.append(Finding("CIM002", c.id,
                                    f"change file from_rev {c.from_rev} differs from register rev {rev}"))
    obsolete = set()
    seed_ids = {c.id for c in change.changed}
    start = {sid: (0, sid, "seed") for sid in seed_ids}
    wu, cyc = where_used(reg, change.changed, include_obsolete, obsolete)
    findings += cyc
    for oid, (_, path, reason) in wu.items():
        start.setdefault(oid, (0, path, reason))
    reached = link_walk(reg, start, seed_ids, max_depth, include_obsolete, obsolete)
    rows = []
    for oid, (depth, path, reason) in reached.items():
        o = reg.objects[oid]
        rows.append(Row(oid, o.kind, o.rev, o.status, action_for(o.kind, reason), reason, path, depth))
    rows.sort(key=lambda r: (r.depth, KIND_ORDER.index(r.kind), r.id))
    if obsolete and not include_obsolete:
        findings.append(Finding("CIM005", "-", f"{len(obsolete)} obsolete object(s) reached and "
                                f"not listed: {', '.join(sorted(obsolete))}"))
    findings += gap_findings(reg, rows)
    findings = sorted(set(findings), key=lambda f: (f.code, f.id, f.message))
    return Result(change, rows, stock_summary(reg, rows), findings, max_depth)
