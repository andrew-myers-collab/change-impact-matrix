"""Data classes and fixed vocabularies."""
from dataclasses import dataclass, field
from decimal import Decimal

KINDS = ("item", "document", "validation", "label", "process")
KIND_ORDER = ("item", "process", "document", "label", "validation")
PLURAL = {"item": "items", "document": "documents", "label": "labels",
          "validation": "validations", "process": "processes"}
STATUSES = ("draft", "released", "obsolete")
STOCK_STATUSES = ("available", "quarantine", "wip", "in_transit")

# relation -> (allowed source kind, allowed target kinds)
RELATIONS = {
    "specifies": ("document", ("item", "process", "label")),
    "verifies": ("validation", ("item", "process", "document")),
    "labels": ("label", ("item",)),
    "references": ("document", ("document",)),
    "uses": ("process", ("item",)),
    "produces": ("process", ("item",)),
}

SEVERITY = {
    "CIM001": "error", "CIM002": "warning", "CIM003": "error",
    "CIM004": "warning", "CIM005": "info", "CIM006": "warning",
    "CIM007": "warning", "CIM008": "warning", "CIM009": "warning",
    "CIM010": "info",
}

PERSON_LINE = "This list supports an impact assessment. A person confirms each row."
DISPOSITION = "to be decided by a person"


class InputError(Exception):
    """Bad input file or argument (exit 2)."""


@dataclass(frozen=True)
class Obj:
    id: str
    kind: str
    rev: str
    status: str
    title: str


@dataclass(frozen=True)
class Link:
    source: str
    relation: str
    target: str


@dataclass(frozen=True)
class BomLine:
    parent: str
    child: str
    qty: Decimal


@dataclass(frozen=True)
class StockLine:
    item: str
    location: str
    lot: str
    qty: Decimal
    stock_status: str


@dataclass(frozen=True)
class Changed:
    id: str
    kind: str
    from_rev: str
    to_rev: str
    interchangeable: object  # True, False, or None for non-items


@dataclass(frozen=True)
class Change:
    change_id: str
    title: str
    changed: tuple

    def to_dict(self):
        return {"change_id": self.change_id, "title": self.title,
                "changed": [{"id": c.id, "kind": c.kind, "from_rev": c.from_rev,
                             "to_rev": c.to_rev, "interchangeable": c.interchangeable}
                            for c in self.changed]}


@dataclass(frozen=True)
class Finding:
    code: str
    id: str
    message: str

    @property
    def severity(self):
        return SEVERITY[self.code]

    def to_dict(self):
        return {"code": self.code, "severity": self.severity, "id": self.id,
                "message": self.message}


@dataclass(frozen=True)
class Row:
    id: str
    kind: str
    rev: str
    status: str
    action: str
    reason: str
    path: str
    depth: int

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "rev": self.rev, "status": self.status,
                "action": self.action, "reason": self.reason, "path": self.path,
                "depth": self.depth}


@dataclass
class Result:
    change: Change
    rows: list
    stock: list
    findings: list
    max_depth: int


@dataclass
class Register:
    objects: dict
    bom: list
    links: list
    stock: list
    # Derived fields, filled in __post_init__.
    valid_links: list = field(default_factory=list)
    link_problems: list = field(default_factory=list)
    valid_bom: list = field(default_factory=list)
    bom_problems: list = field(default_factory=list)
    parents: dict = field(default_factory=dict)
    children: dict = field(default_factory=dict)
    incoming: dict = field(default_factory=dict)
    linked: set = field(default_factory=set)

    def __post_init__(self):
        for ln in self.links:
            probs = []
            if ln.relation not in RELATIONS:
                probs.append(f"unknown relation '{ln.relation}'")
            for x in (ln.source, ln.target):
                if x not in self.objects:
                    probs.append(f"unknown object ID {x}")
            if not probs:
                src_kind, tgt_kinds = RELATIONS[ln.relation]
                sk, tk = self.objects[ln.source].kind, self.objects[ln.target].kind
                if sk != src_kind or tk not in tgt_kinds:
                    probs.append(f"'{ln.relation}' not allowed from {sk} to {tk}")
            if probs:
                self.link_problems.append((ln, "; ".join(probs)))
            else:
                self.valid_links.append(ln)
                self.incoming.setdefault(ln.target, []).append(ln)
                self.linked.add((ln.target, ln.relation))
        for links in self.incoming.values():
            links.sort(key=lambda x: (x.source, x.relation))
        for b in self.bom:
            missing = [x for x in (b.parent, b.child) if x not in self.objects]
            if missing:
                self.bom_problems.append((b, "unknown item " + ", ".join(missing)))
                continue
            self.valid_bom.append(b)
            self.parents.setdefault(b.child, set()).add(b.parent)
            self.children.setdefault(b.parent, set()).add(b.child)
        self.parents = {k: sorted(v) for k, v in self.parents.items()}
        self.children = {k: sorted(v) for k, v in self.children.items()}
