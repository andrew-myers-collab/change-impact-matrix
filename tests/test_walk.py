from tests.helpers import TmpCase, codes, ids


class WalkTests(TmpCase):
    CHAIN = dict(objects=["A item", "B item", "C item"], bom=[("A", "B", "1"), ("B", "C", "2")])

    def test_where_used_to_root(self):
        res = self.run_impact(self.reg(**self.CHAIN), "C")
        rows = {r.id: r for r in res.rows}
        self.assertEqual(ids(res), ["A", "B", "C"])
        self.assertEqual(rows["A"].reason, "where-used")
        self.assertEqual(rows["A"].path, "C <bom- B <bom- A")
        self.assertEqual(rows["A"].depth, 0)

    def test_interchangeable_stops_at_parent(self):
        res = self.run_impact(self.reg(**self.CHAIN), "C", inter=True)
        self.assertEqual(ids(res), ["B", "C"])
        self.assertEqual(res.rows[0].reason, "where-used-interchangeable")

    def test_shared_part_two_parents(self):
        reg = self.reg(["R item", "P1 item", "P2 item", "S item"],
                       bom=[("R", "P1", "1"), ("P1", "S", "1"), ("P2", "S", "1")])
        res = self.run_impact(reg, "S")
        self.assertEqual(ids(res), ["P1", "P2", "R", "S"])

    def test_cycle_stops_with_cim004(self):
        reg = self.reg(["A item", "B item"], bom=[("A", "B", "1"), ("B", "A", "1")])
        res = self.run_impact(reg, "A")
        self.assertEqual(ids(res), ["A", "B"])
        cyc = [f for f in res.findings if f.code == "CIM004"]
        self.assertEqual(len(cyc), 1)
        self.assertIn("A > B > A", cyc[0].message)

    def test_link_incoming_direction(self):
        reg = self.reg(["I item", "D document"], links=[("D", "specifies", "I")])
        self.assertEqual(ids(self.run_impact(reg, "I")), ["I", "D"])
        # A changed document does not reach the item it specifies.
        self.assertEqual(ids(self.run_impact(reg, "D")), ["D"])

    def test_references_direction(self):
        reg = self.reg(["I item", "D1 document", "D2 document"],
                       links=[("D1", "references", "D2"), ("D2", "specifies", "I")])
        res = self.run_impact(reg, "D2")
        self.assertEqual(ids(res), ["D2", "D1"])
        self.assertEqual(res.rows[1].reason, "references")
        self.assertEqual(ids(self.run_impact(reg, "D1")), ["D1"])
        # D2 is reached but not changed, so D1 that references it is not followed.
        self.assertEqual(ids(self.run_impact(reg, "I")), ["I", "D2"])

    def test_process_followed(self):
        reg = self.reg(["I item", "P process", "W document", "V validation"],
                       links=[("P", "uses", "I"), ("W", "specifies", "P"), ("V", "verifies", "P")])
        res = self.run_impact(reg, "I")
        self.assertEqual([(r.id, r.depth) for r in res.rows], [("I", 0), ("P", 1), ("W", 2), ("V", 2)])

    DEEP = dict(objects=["I item", "P process", "W document", "V validation"],
                links=[("P", "uses", "I"), ("W", "specifies", "P"), ("V", "verifies", "W")])

    def test_depth_limit_1(self):
        res = self.run_impact(self.reg(**self.DEEP), "I", max_depth=1)
        self.assertEqual(ids(res), ["I", "P"])

    def test_depth_limit_3(self):
        reg = self.reg(**self.DEEP)
        res = self.run_impact(reg, "I", max_depth=3)
        self.assertEqual([(r.id, r.depth) for r in res.rows], [("I", 0), ("P", 1), ("W", 2), ("V", 3)])
        self.assertNotIn("V", ids(self.run_impact(reg, "I", max_depth=2)))

    def test_smallest_depth_kept(self):
        reg = self.reg(["I item", "P process", "D document"],
                       links=[("P", "uses", "I"), ("D", "specifies", "P"), ("D", "specifies", "I")])
        row = [r for r in self.run_impact(reg, "I").rows if r.id == "D"][0]
        self.assertEqual((row.depth, row.path), (1, "I <specifies- D"))

    def test_tie_on_path(self):
        reg = self.reg(["I1 item", "I2 item", "D document"],
                       links=[("D", "specifies", "I2"), ("D", "specifies", "I1")])
        res = self.run_impact(reg, "I2", "I1")
        row = [r for r in res.rows if r.id == "D"][0]
        self.assertEqual(row.path, "I1 <specifies- D")
        self.assertEqual(sum(1 for r in res.rows if r.id == "D"), 1)

    OBS = dict(objects=["I item", "D document A obsolete"], links=[("D", "specifies", "I")])

    def test_obsolete_skipped(self):
        res = self.run_impact(self.reg(**self.OBS), "I")
        self.assertEqual(ids(res), ["I"])
        self.assertIn("CIM005", codes(res))

    def test_include_obsolete(self):
        res = self.run_impact(self.reg(**self.OBS), "I", include_obsolete=True)
        self.assertEqual(ids(res), ["I", "D"])
        self.assertNotIn("CIM005", codes(res))
