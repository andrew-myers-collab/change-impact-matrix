import unittest

from change_impact.actions import ACTIONS, action_for
from tests.helpers import run_cli


class ActionTests(unittest.TestCase):
    def test_item_seed(self):
        self.assertEqual(action_for("item", "seed"), "change")

    def test_item_where_used(self):
        self.assertEqual(action_for("item", "where-used"), "revise-assess")

    def test_item_where_used_interchangeable(self):
        self.assertEqual(action_for("item", "where-used-interchangeable"), "review")

    def test_document_specifies(self):
        self.assertEqual(action_for("document", "specifies"), "review-update")

    def test_document_references(self):
        self.assertEqual(action_for("document", "references"), "review-update")

    def test_label(self):
        self.assertEqual(action_for("label", "labels"), "review-artwork")

    def test_validation(self):
        self.assertEqual(action_for("validation", "verifies"), "assess-revalidation")

    def test_process(self):
        self.assertEqual(action_for("process", "uses"), "assess-process")
        self.assertEqual(action_for("process", "produces"), "assess-process")

    def test_actions_command_prints_table(self):
        code, out, _ = run_cli("actions")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), len(ACTIONS) + 1)
        self.assertIn("assess-revalidation", out)
