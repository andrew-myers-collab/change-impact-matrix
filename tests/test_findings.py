from change_impact.checks import register_checks
from tests.helpers import TmpCase, codes


def by_code(findings, code):
    return [f for f in findings if f.code == code]


class FindingTests(TmpCase):
    def test_cim002_from_rev_differs(self):
        reg = self.reg(["I item B", "D document"], links=[("D", "specifies", "I")])
        res = self.run_impact(reg, "I", from_rev="A")
        f = by_code(res.findings, "CIM002")
        self.assertEqual(len(f), 1)
        self.assertIn("from_rev A differs from register rev B", f[0].message)
        self.assertNotIn("CIM002", codes(self.run_impact(reg, "I", from_rev="B")))

    def test_cim003_unknown_relation(self):
        reg = self.reg(["I item", "D document"], links=[("D", "owns", "I")])
        f = by_code(register_checks(reg), "CIM003")
        self.assertEqual(len(f), 1)
        self.assertIn("unknown relation 'owns'", f[0].message)
        self.assertEqual(f[0].severity, "error")

    def test_cim003_unknown_id(self):
        reg = self.reg(["D document"], links=[("D", "specifies", "GHOST")])
        f = by_code(register_checks(reg), "CIM003")
        self.assertIn("unknown object ID GHOST", f[0].message)

    def test_cim003_kind_not_allowed(self):
        reg = self.reg(["I item", "L label"], links=[("L", "specifies", "I")])
        f = by_code(register_checks(reg), "CIM003")
        self.assertIn("'specifies' not allowed from label to item", f[0].message)
        self.assertEqual(reg.valid_links, [])

    def test_cim005_counts_obsolete(self):
        reg = self.reg(["I item", "D1 document A obsolete", "D2 document A obsolete"],
                       links=[("D1", "specifies", "I"), ("D2", "specifies", "I")])
        f = by_code(self.run_impact(reg, "I").findings, "CIM005")
        self.assertEqual(f[0].severity, "info")
        self.assertIn("2 obsolete object(s)", f[0].message)
        self.assertIn("D1, D2", f[0].message)

    def test_cim006_no_controlling_document(self):
        reg = self.reg(["I item", "L label"], links=[("L", "labels", "I")])
        f = by_code(self.run_impact(reg, "I").findings, "CIM006")
        self.assertEqual([x.id for x in f], ["I"])

    def test_cim007_root_without_label(self):
        reg = self.reg(["R item", "C item", "D document", "E document"],
                       bom=[("R", "C", "1")],
                       links=[("D", "specifies", "R"), ("E", "specifies", "C")])
        f = by_code(self.run_impact(reg, "C").findings, "CIM007")
        self.assertEqual([x.id for x in f], ["R"])
        reg = self.reg(["R item", "C item", "D document", "E document", "L label"],
                       bom=[("R", "C", "1")],
                       links=[("D", "specifies", "R"), ("E", "specifies", "C"), ("L", "labels", "R")])
        self.assertNotIn("CIM007", codes(self.run_impact(reg, "C")))

    def test_cim008_sibling_verified(self):
        reg = self.reg(["R item", "A item", "B item", "V validation"],
                       bom=[("R", "A", "1"), ("R", "B", "1")], links=[("V", "verifies", "B")])
        f = by_code(self.run_impact(reg, "A", inter=True).findings, "CIM008")
        self.assertEqual([x.id for x in f], ["A"])
        self.assertIn("sibling B has one", f[0].message)

    def test_cim010_lonely_object(self):
        reg = self.reg(["I item", "D document", "X document"], links=[("D", "specifies", "I")])
        f = by_code(register_checks(reg), "CIM010")
        self.assertEqual([x.id for x in f], ["X"])

    def test_cim009_bom_unknown_item(self):
        reg = self.reg(["I item"], bom=[("I", "GHOST", "1")])
        f = by_code(register_checks(reg), "CIM009")
        self.assertIn("unknown item GHOST", f[0].message)
