import json

from change_impact import report
from change_impact.model import DISPOSITION
from tests.helpers import TmpCase


class ReportTests(TmpCase):
    def result(self):
        reg = self.reg(["I item", "D document"], links=[("D", "specifies", "I")],
                       stock=[("I", "WH-A", "L1", "10", "available"),
                              ("I", "WH-B", "L2", "2.5", "available"),
                              ("I", "QA", "L3", "3", "quarantine"),
                              ("OTHER", "WH-A", "L4", "99", "available")])
        return self.run_impact(reg, "I")

    def test_stock_sums_per_status(self):
        stock = self.result().stock
        self.assertEqual(len(stock), 1)
        self.assertEqual((stock[0]["available"], stock[0]["quarantine"], stock[0]["wip"],
                          stock[0]["in_transit"]), ("12.5", "3", "0", "0"))

    def test_disposition_text_fixed(self):
        res = self.result()
        self.assertEqual(res.stock[0]["disposition"], "to be decided by a person")
        self.assertEqual(DISPOSITION, "to be decided by a person")
        self.assertIn("to be decided by a person", report.to_text(res))

    def test_csv_header(self):
        lines = report.to_csv(self.result()).splitlines()
        self.assertEqual(lines[0], "depth,id,kind,rev,status,action,reason,path")
        self.assertEqual(lines[1], "0,I,item,A,released,change,seed,I")

    def test_markdown_table(self):
        md = report.to_md(self.result())
        self.assertIn("| depth | id | kind | rev | status | action | reason | path |", md)
        self.assertIn("| 1 | D | document | A | released | review-update | specifies | `I <specifies- D` |", md)

    def test_json_sorted_keys(self):
        out = report.to_json(self.result())
        data = json.loads(out)
        self.assertEqual(out, json.dumps(data, indent=2, sort_keys=True) + "\n")
        self.assertEqual(list(data), sorted(data))
        self.assertEqual(sorted(data["rows"][0]),
                         ["action", "depth", "id", "kind", "path", "reason", "rev", "status"])
