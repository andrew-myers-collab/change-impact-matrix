"""Write the synthetic sample register and change files (stdlib, deterministic).

Usage: python tools/gen_samples.py [OUTDIR]   (default: samples/ next to this folder)
"""
import csv
import json
import sys
from pathlib import Path

OBJECTS = [
    ("DEMO-1000", "item", "A", "released", "Demo finished unit"),
    ("DEMO-2001", "item", "A", "released", "Demo upper subassembly"),
    ("DEMO-2002", "item", "A", "released", "Demo lower subassembly"),
    ("DEMO-3001", "item", "B", "released", "Demo bracket"),
    ("DEMO-3002", "item", "A", "released", "Demo plate"),
    ("DEMO-3003", "item", "A", "released", "Demo screw"),
    ("DEMO-3004", "item", "A", "released", "Demo housing"),
    ("DEMO-3005", "item", "A", "released", "Demo spacer"),
    ("DEMO-3006", "item", "A", "released", "Demo gasket"),
    ("LBL-1000", "label", "A", "released", "Demo unit label"),
    ("DOC-DWG-1000", "document", "A", "released", "Drawing demo finished unit"),
    ("DOC-DWG-2001", "document", "A", "released", "Drawing demo upper subassembly"),
    ("DOC-DWG-2002", "document", "A", "released", "Drawing demo lower subassembly"),
    ("DOC-DWG-3001", "document", "B", "released", "Drawing demo bracket"),
    ("DOC-DWG-3001-OLD", "document", "A", "obsolete", "Old drawing demo bracket"),
    ("DOC-DWG-3002", "document", "A", "released", "Drawing demo plate"),
    ("DOC-DWG-3003", "document", "A", "released", "Drawing demo screw"),
    ("DOC-DWG-3004", "document", "A", "released", "Drawing demo housing"),
    ("DOC-DWG-3006", "document", "A", "released", "Drawing demo gasket"),
    ("DOC-WI-020", "document", "B", "released", "Work instruction upper assembly"),
    ("DOC-WI-030", "document", "A", "released", "Work instruction final assembly"),
    ("DOC-WI-099", "document", "A", "draft", "Work instruction with broken link"),
    ("DOC-SPEC-010", "document", "A", "released", "Demo material specification"),
    ("DOC-SPEC-011", "document", "A", "released", "Demo label specification"),
    ("PROC-ASSY-01", "process", "A", "released", "Demo upper assembly process"),
    ("VAL-OQ-01", "validation", "A", "released", "Demo OQ upper assembly"),
    ("VAL-TMV-02", "validation", "A", "released", "Demo test method validation"),
    ("VAL-PQ-03", "validation", "A", "released", "Demo PQ lower subassembly"),
]

BOM = [
    ("DEMO-1000", "DEMO-2001", "1"),
    ("DEMO-1000", "DEMO-2002", "1"),
    ("DEMO-2001", "DEMO-3001", "4"),
    ("DEMO-2001", "DEMO-3002", "1"),
    ("DEMO-2001", "DEMO-3003", "8"),
    ("DEMO-2002", "DEMO-3003", "4"),
    ("DEMO-2002", "DEMO-3004", "1"),
    ("DEMO-2002", "DEMO-3005", "2"),
    ("DEMO-2002", "DEMO-3006", "1"),
]
CYCLE_LINE = ("DEMO-3001", "DEMO-1000", "1")  # register_cycle only

LINKS = [
    ("DOC-DWG-1000", "specifies", "DEMO-1000"),
    ("DOC-DWG-2001", "specifies", "DEMO-2001"),
    ("DOC-DWG-2002", "specifies", "DEMO-2002"),
    ("DOC-DWG-3001", "specifies", "DEMO-3001"),
    ("DOC-DWG-3001-OLD", "specifies", "DEMO-3001"),
    ("DOC-DWG-3002", "specifies", "DEMO-3002"),
    ("DOC-DWG-3003", "specifies", "DEMO-3003"),
    ("DOC-DWG-3004", "specifies", "DEMO-3004"),
    ("DOC-DWG-3006", "specifies", "DEMO-3006"),
    ("DOC-WI-020", "specifies", "PROC-ASSY-01"),
    ("DOC-WI-020", "references", "DOC-SPEC-010"),
    ("DOC-WI-030", "specifies", "DEMO-1000"),
    ("DOC-WI-030", "references", "DOC-DWG-1000"),
    ("DOC-SPEC-010", "specifies", "DEMO-3002"),
    ("DOC-SPEC-011", "specifies", "LBL-1000"),
    ("DOC-WI-099", "specifies", "DEMO-9999"),
    ("LBL-1000", "labels", "DEMO-1000"),
    ("PROC-ASSY-01", "uses", "DEMO-3001"),
    ("PROC-ASSY-01", "produces", "DEMO-2001"),
    ("VAL-OQ-01", "verifies", "PROC-ASSY-01"),
    ("VAL-TMV-02", "verifies", "DOC-SPEC-010"),
    ("VAL-PQ-03", "verifies", "DEMO-2002"),
]

STOCK = [
    ("DEMO-3001", "WH-A", "LOT-DEMO-01", "250", "available"),
    ("DEMO-3001", "WH-B", "LOT-DEMO-02", "120.5", "available"),
    ("DEMO-3001", "QA-HOLD", "LOT-DEMO-03", "40", "quarantine"),
    ("DEMO-3001", "LINE-1", "LOT-DEMO-04", "64", "wip"),
    ("DEMO-3001", "TRUCK", "LOT-DEMO-05", "500", "in_transit"),
    ("DEMO-2001", "WH-A", "LOT-DEMO-11", "30", "available"),
    ("DEMO-2001", "QA-HOLD", "LOT-DEMO-12", "5", "quarantine"),
    ("DEMO-2001", "LINE-1", "LOT-DEMO-13", "12", "wip"),
    ("DEMO-2001", "TRUCK", "LOT-DEMO-14", "20", "in_transit"),
    ("DEMO-1000", "WH-A", "LOT-DEMO-21", "18", "available"),
    ("DEMO-1000", "WH-C", "LOT-DEMO-22", "7", "available"),
    ("DEMO-1000", "QA-HOLD", "LOT-DEMO-23", "2", "quarantine"),
    ("DEMO-1000", "LINE-2", "LOT-DEMO-24", "4", "wip"),
    ("DEMO-1000", "TRUCK", "LOT-DEMO-25", "10", "in_transit"),
]

CHANGES = {
    "ecr_part.json": {"change_id": "ECR-DEMO-001", "title": "Thicker bracket",
                      "changed": [{"id": "DEMO-3001", "from_rev": "B", "to_rev": "C",
                                   "interchangeable": False}]},
    "ecr_part_interchangeable.json": {"change_id": "ECR-DEMO-002", "title": "Bracket surface finish",
                                      "changed": [{"id": "DEMO-3001", "from_rev": "B", "to_rev": "C",
                                                   "interchangeable": True}]},
    "ecr_doc.json": {"change_id": "ECR-DEMO-003", "title": "Material spec update",
                     "changed": [{"id": "DOC-SPEC-010", "from_rev": "A", "to_rev": "B"}]},
    "ecr_unknown.json": {"change_id": "ECR-DEMO-004", "title": "Unknown part",
                         "changed": [{"id": "DEMO-9998", "from_rev": "A", "to_rev": "B",
                                      "interchangeable": False}]},
}


def _csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def _register(folder, bom):
    folder.mkdir(parents=True, exist_ok=True)
    _csv(folder / "objects.csv", ["id", "kind", "rev", "status", "title"], OBJECTS)
    _csv(folder / "bom.csv", ["parent", "child", "qty"], bom)
    _csv(folder / "links.csv", ["source", "relation", "target"], LINKS)
    _csv(folder / "stock.csv", ["item", "location", "lot", "qty", "stock_status"], STOCK)


def write_samples(root):
    root = Path(root)
    _register(root / "register", BOM)
    _register(root / "register_cycle", BOM + [CYCLE_LINE])
    changes = root / "changes"
    changes.mkdir(parents=True, exist_ok=True)
    for name, data in CHANGES.items():
        (changes / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "samples"
    write_samples(out)
    print(f"wrote samples to {out}")
