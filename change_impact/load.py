"""Read the register CSV files and the change JSON file."""
import csv
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .model import (KINDS, STATUSES, STOCK_STATUSES, BomLine, Change, Changed,
                    InputError, Link, Obj, Register, StockLine)


def read_csv(path, required):
    """Return (line number, row dict) pairs with only the required columns, trimmed."""
    path = Path(path)
    if not path.is_file():
        raise InputError(f"{path.name}: file not found in {path.parent}")
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = [h.strip() for h in (reader.fieldnames or [])]
        for col in required:
            if col not in header:
                raise InputError(f"{path.name}: missing column '{col}'")
        reader.fieldnames = header
        return [(n, {k: (row.get(k) or "").strip() for k in required})
                for n, row in enumerate(reader, start=2)]


def _decimal(text, where):
    try:
        d = Decimal(text)
    except InvalidOperation:
        d = None
    if d is None or not d.is_finite():
        raise InputError(f"{where}: bad qty '{text}'")
    return d


def _need(value, where, col):
    if not value:
        raise InputError(f"{where}: empty {col}")
    return value


def load_register(data_dir):
    d = Path(data_dir)
    if not d.is_dir():
        raise InputError(f"data folder not found: {d}")
    objects = {}
    for n, r in read_csv(d / "objects.csv", ["id", "kind", "rev", "status", "title"]):
        where = f"objects.csv line {n}"
        oid = _need(r["id"], where, "id")
        if r["kind"] not in KINDS:
            raise InputError(f"{where}: unknown kind '{r['kind']}'")
        if r["status"] not in STATUSES:
            raise InputError(f"{where}: bad status '{r['status']}'")
        if oid in objects:
            raise InputError(f"{where}: duplicate id {oid}")
        objects[oid] = Obj(oid, r["kind"], r["rev"], r["status"], r["title"])
    bom = []
    for n, r in read_csv(d / "bom.csv", ["parent", "child", "qty"]):
        where = f"bom.csv line {n}"
        bom.append(BomLine(_need(r["parent"], where, "parent"), _need(r["child"], where, "child"),
                           _decimal(r["qty"], where)))
    links = []
    for n, r in read_csv(d / "links.csv", ["source", "relation", "target"]):
        where = f"links.csv line {n}"
        links.append(Link(_need(r["source"], where, "source"), r["relation"],
                          _need(r["target"], where, "target")))
    stock = []
    for n, r in read_csv(d / "stock.csv", ["item", "location", "lot", "qty", "stock_status"]):
        where = f"stock.csv line {n}"
        if r["stock_status"] not in STOCK_STATUSES:
            raise InputError(f"{where}: bad stock_status '{r['stock_status']}'")
        stock.append(StockLine(_need(r["item"], where, "item"), r["location"], r["lot"],
                               _decimal(r["qty"], where), r["stock_status"]))
    return Register(objects, bom, links, stock)


def load_change(path, reg):
    """Read the change file and check it against the register."""
    path = Path(path)
    name = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise InputError(f"{name}: cannot read ({e.strerror})")
    except ValueError as e:
        raise InputError(f"{name}: bad JSON ({e})")
    if not isinstance(data, dict):
        raise InputError(f"{name}: top level must be an object")
    change_id = str(data.get("change_id") or "").strip()
    if not change_id:
        raise InputError(f"{name}: missing change_id")
    entries = data.get("changed")
    if not isinstance(entries, list) or not entries:
        raise InputError(f"{name}: 'changed' must be a non-empty list")
    changed = []
    for e in entries:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not e["id"].strip():
            raise InputError(f"{name}: each changed entry needs an 'id'")
        oid = e["id"].strip()
        obj = reg.objects.get(oid)
        if obj is None:
            raise InputError(f"CIM001 {oid}: changed object not in register")
        inter = e.get("interchangeable")
        if obj.kind == "item":
            if not isinstance(inter, bool):
                raise InputError(f"{name}: changed item {oid} needs 'interchangeable' true or false")
        else:
            inter = None
        changed.append(Changed(oid, obj.kind, str(e.get("from_rev") or "").strip(),
                               str(e.get("to_rev") or "").strip(), inter))
    return Change(change_id, str(data.get("title") or ""), tuple(changed))
