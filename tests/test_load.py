from change_impact.load import load_register
from change_impact.model import InputError
from tests.helpers import TmpCase, run_cli


class LoadTests(TmpCase):
    def test_missing_column(self):
        self.write(["I1 item"], headers={"objects.csv": ["id", "kind", "rev", "status"]})
        with self.assertRaisesRegex(InputError, "objects.csv: missing column 'title'"):
            load_register(self.dir)
        code, _, err = run_cli("check", "--data", self.dir)
        self.assertEqual(code, 2)
        self.assertIn("title", err)

    def test_unknown_kind(self):
        self.write(["I1 widget"])
        with self.assertRaisesRegex(InputError, "unknown kind 'widget'"):
            load_register(self.dir)

    def test_bad_status(self):
        self.write(["I1 item A retired"])
        with self.assertRaisesRegex(InputError, "bad status 'retired'"):
            load_register(self.dir)

    def test_bad_qty(self):
        self.write(["I1 item"], stock=[("I1", "WH", "L1", "ten", "available")])
        with self.assertRaisesRegex(InputError, "stock.csv line 2: bad qty 'ten'"):
            load_register(self.dir)

    def test_item_without_interchangeable_exits_2(self):
        self.write(["I1 item"])
        path = self.change_file({"change_id": "ECR-T", "changed": [{"id": "I1"}]})
        code, _, err = run_cli("impact", "--data", self.dir, "--change", path)
        self.assertEqual(code, 2)
        self.assertIn("interchangeable", err)

    def test_unknown_change_id_exits_2(self):
        self.write(["I1 item"])
        path = self.change_file({"change_id": "ECR-T",
                                 "changed": [{"id": "NOPE", "interchangeable": False}]})
        code, out, err = run_cli("impact", "--data", self.dir, "--change", path)
        self.assertEqual(code, 2)
        self.assertIn("CIM001", err)
        self.assertEqual(out, "")
