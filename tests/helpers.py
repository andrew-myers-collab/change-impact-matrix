"""Shared test helpers: build small registers in a temp folder and run the CLI."""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from change_impact import cli
from change_impact.load import load_register
from change_impact.model import Change, Changed
from change_impact.walk import analyze

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"

HEADERS = {
    "objects.csv": ["id", "kind", "rev", "status", "title"],
    "bom.csv": ["parent", "child", "qty"],
    "links.csv": ["source", "relation", "target"],
    "stock.csv": ["item", "location", "lot", "qty", "stock_status"],
}


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class TmpCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, objects, bom=(), links=(), stock=(), headers=None):
        """objects: 'ID kind [rev] [status]' strings; bom/links/stock: tuples."""
        rows = {"objects.csv": [], "bom.csv": list(bom), "links.csv": list(links),
                "stock.csv": list(stock)}
        for spec in objects:
            parts = spec.split()
            parts += ["A", "released"][len(parts) - 2:]
            rows["objects.csv"].append(parts[:4] + ["title " + parts[0]])
        for name, data in rows.items():
            with open(self.dir / name, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow((headers or {}).get(name, HEADERS[name]))
                w.writerows(data)
        return self.dir

    def reg(self, *a, **k):
        self.write(*a, **k)
        return load_register(self.dir)

    def change(self, reg, *ids, inter=False, from_rev=""):
        return Change("ECR-T", "test", tuple(
            Changed(i, reg.objects[i].kind, from_rev, "", inter if reg.objects[i].kind == "item" else None)
            for i in ids))

    def run_impact(self, reg, *ids, inter=False, from_rev="", **kw):
        return analyze(reg, self.change(reg, *ids, inter=inter, from_rev=from_rev), **kw)

    def change_file(self, data):
        path = self.dir / "change.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


def ids(result):
    return [r.id for r in result.rows]


def codes(result):
    return sorted(f.code for f in result.findings)
