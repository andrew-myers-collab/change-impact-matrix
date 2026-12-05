"""Register checks (CIM003, CIM004, CIM009, CIM010) and result gap checks (CIM006-CIM008)."""
from .model import Finding


def canon_cycle(nodes):
    """Rotate a cycle (child > parent order) so the smallest ID is first; close it."""
    nodes = list(nodes)
    i = nodes.index(min(nodes))
    nodes = nodes[i:] + nodes[:i]
    return tuple(nodes + [nodes[0]])


def cycle_finding(cycle):
    return Finding("CIM004", cycle[0], "BOM cycle (child > parent): " + " > ".join(cycle))


def bom_cycles(parents):
    """Find cycles in the child -> parent graph with a depth-first search."""
    state, found = {}, set()

    def visit(node, stack):
        state[node] = 1
        stack.append(node)
        for p in parents.get(node, ()):
            if state.get(p) == 1:
                found.add(canon_cycle(stack[stack.index(p):]))
            elif p not in state:
                visit(p, stack)
        stack.pop()
        state[node] = 2

    for node in sorted(parents):
        if node not in state:
            visit(node, [])
    return sorted(found)


def register_checks(reg):
    out = [Finding("CIM003", ln.source, f"link {ln.source} {ln.relation} {ln.target}: {msg}")
           for ln, msg in reg.link_problems]
    out += [cycle_finding(c) for c in bom_cycles(reg.parents)]
    out += [Finding("CIM009", b.parent, f"BOM line {b.parent} > {b.child}: {msg}")
            for b, msg in reg.bom_problems]
    used = {x for ln in reg.links for x in (ln.source, ln.target)}
    used |= {x for b in reg.bom for x in (b.parent, b.child)}
    out += [Finding("CIM010", oid, "object has no link and no BOM line")
            for oid in sorted(reg.objects) if oid not in used]
    return out


def gap_findings(reg, rows):
    out = []
    for r in rows:
        if r.kind == "item":
            if (r.id, "specifies") not in reg.linked:
                out.append(Finding("CIM006", r.id,
                                   "affected item has no specifies link (no controlling document)"))
            if (r.status == "released" and not reg.parents.get(r.id)
                    and (r.id, "labels") not in reg.linked):
                out.append(Finding("CIM007", r.id, "affected released BOM root item has no labels "
                                   "link (finished item with no label in the register)"))
        if r.kind in ("item", "process") and (r.id, "verifies") not in reg.linked:
            sibs = sorted({s for p in reg.parents.get(r.id, ()) for s in reg.children.get(p, ())
                           if s != r.id and (s, "verifies") in reg.linked})
            if sibs:
                out.append(Finding("CIM008", r.id, f"affected {r.kind} has no verifies link; "
                                   f"sibling {', '.join(sibs)} has one"))
    return out
