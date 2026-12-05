import importlib.util
import json
import tempfile
from pathlib import Path

from tests.helpers import ROOT, SAMPLES, TmpCase, run_cli

REG = SAMPLES / "register"
CHG = SAMPLES / "changes"

# Planted expected rows: (id, action, depth), in output order.
DEMO_ROWS = [
    ("DEMO-1000", "revise-assess", 0),
    ("DEMO-2001", "revise-assess", 0),
    ("DEMO-3001", "change", 0),
    ("PROC-ASSY-01", "assess-process", 1),
    ("DOC-DWG-1000", "review-update", 1),
    ("DOC-DWG-2001", "review-update", 1),
    ("DOC-DWG-3001", "review-update", 1),
    ("DOC-WI-030", "review-update", 1),
    ("LBL-1000", "review-artwork", 1),
    ("DOC-SPEC-011", "review-update", 2),
    ("DOC-WI-020", "review-update", 2),
    ("VAL-OQ-01", "assess-revalidation", 2),
]
INTERCHANGEABLE_ROWS = [
    ("DEMO-2001", "review", 0),
    ("DEMO-3001", "change", 0),
    ("PROC-ASSY-01", "assess-process", 1),
    ("DOC-DWG-2001", "review-update", 1),
    ("DOC-DWG-3001", "review-update", 1),
    ("DOC-WI-020", "review-update", 2),
    ("VAL-OQ-01", "assess-revalidation", 2),
]
FORBIDDEN = ("approved", "compliant", "no impact")
PERSON = "This list supports an impact assessment. A person confirms each row."


def impact_json(change, data=REG):
    code, out, _ = run_cli("impact", "--data", data, "--change", CHG / change, "--format", "json")
    return code, json.loads(out)


class CliTests(TmpCase):
    def test_exit_codes(self):
        self.write(["I item", "D document", "L label"],
                   links=[("D", "specifies", "I"), ("L", "labels", "I")])
        path = self.change_file({"change_id": "ECR-T", "changed": [
            {"id": "I", "from_rev": "A", "to_rev": "B", "interchangeable": False}]})
        self.assertEqual(run_cli("impact", "--data", self.dir, "--change", path)[0], 0)
        self.assertEqual(run_cli("impact", "--data", REG, "--change", CHG / "ecr_part.json")[0], 1)
        self.assertEqual(run_cli("impact", "--data", REG, "--change", CHG / "ecr_unknown.json")[0], 2)
        self.assertEqual(run_cli("check", "--data", self.dir)[0], 0)
        self.assertEqual(run_cli("check", "--data", REG)[0], 1)
        self.assertEqual(run_cli("neighbors", "--data", REG, "--id", "DEMO-3001")[0], 0)
        self.assertEqual(run_cli("neighbors", "--data", REG, "--id", "NOPE")[0], 2)

    def test_demo_matrix(self):
        code, data = impact_json("ecr_part.json")
        self.assertEqual(code, 1)
        self.assertEqual([(r["id"], r["action"], r["depth"]) for r in data["rows"]], DEMO_ROWS)
        self.assertEqual(sorted(f["code"] for f in data["findings"]), ["CIM003", "CIM005", "CIM008"])
        _, small = impact_json("ecr_part_interchangeable.json")
        self.assertEqual([(r["id"], r["action"], r["depth"]) for r in small["rows"]],
                         INTERCHANGEABLE_ROWS)
        self.assertLess(len(small["rows"]), len(data["rows"]))

    def test_generator_deterministic(self):
        spec = importlib.util.spec_from_file_location("gen_samples", ROOT / "tools" / "gen_samples.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            gen.write_samples(a)
            gen.write_samples(b)
            files = sorted(p.relative_to(a) for p in Path(a).rglob("*") if p.is_file())
            self.assertEqual(len(files), 12)
            for rel in files:
                text = (Path(a) / rel).read_text(encoding="utf-8")
                self.assertEqual(text, (Path(b) / rel).read_text(encoding="utf-8"))
                # Committed samples match the generator (text mode, so CRLF is not an issue).
                self.assertEqual(text, (SAMPLES / rel).read_text(encoding="utf-8"), str(rel))

    def test_every_row_has_path_from_seed_and_reason(self):
        for change in ("ecr_part.json", "ecr_part_interchangeable.json", "ecr_doc.json"):
            _, data = impact_json(change)
            seeds = {c["id"] for c in data["change"]["changed"]}
            for r in data["rows"]:
                self.assertTrue(r["reason"])
                self.assertIn(r["path"].split(" ")[0], seeds)
                self.assertTrue(r["path"].endswith(r["id"]))

    def test_doc_change(self):
        _, data = impact_json("ecr_doc.json")
        self.assertEqual([(r["id"], r["reason"]) for r in data["rows"]],
                         [("DOC-SPEC-010", "seed"), ("DOC-WI-020", "references"),
                          ("VAL-TMV-02", "verifies")])

    def test_output_wording(self):
        for fmt in ("text", "md", "json", "csv"):
            for change in ("ecr_part.json", "ecr_doc.json"):
                _, out, _ = run_cli("impact", "--data", REG, "--change", CHG / change, "--format", fmt)
                for word in FORBIDDEN:
                    self.assertNotIn(word, out.lower())
                if fmt != "csv":
                    self.assertIn(PERSON, out)

    def test_cycle_register_and_out_file(self):
        out_file = self.dir / "m.md"
        code, out, _ = run_cli("impact", "--data", SAMPLES / "register_cycle", "--change",
                               CHG / "ecr_part.json", "--format", "md", "--out", out_file)
        self.assertEqual((code, out), (1, ""))
        text = out_file.read_text(encoding="utf-8")
        self.assertEqual(text.count("CIM004"), 1)
        self.assertIn("DEMO-1000 > DEMO-3001 > DEMO-2001 > DEMO-1000", text)
