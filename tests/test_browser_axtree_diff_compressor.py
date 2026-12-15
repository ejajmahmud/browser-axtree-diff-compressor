"""Unit tests for browser_axtree_diff_compressor."""
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from browser_axtree_diff_compressor import AxTreeDiffError, diff_axtrees, flatten_axtree
from browser_axtree_diff_compressor.cli import main


class TestBrowserAxtreeDiffCompressor(unittest.TestCase):
    def test_ignores_volatile_node_ids_and_tracks_deltas(self) -> None:
        prev = {
            "role": "RootWebArea",
            "nodeId": "1",
            "children": [
                {"role": "StaticText", "name": "Title", "nodeId": "2"},
                {"role": "textbox", "name": "Email", "value": "", "nodeId": "3"},
                {"role": "button", "name": "Save", "disabled": True, "nodeId": "4"},
                {"role": "button", "name": "Delete", "nodeId": "5"},
            ],
        }
        curr = {
            "role": "RootWebArea",
            "nodeId": "50",
            "children": [
                {"role": "StaticText", "name": "Title", "nodeId": "51"},
                {"role": "textbox", "name": "Email", "value": "a@b.com", "nodeId": "52"},
                {"role": "button", "name": "Save", "disabled": False, "nodeId": "53"},
                {"role": "link", "name": "Help", "nodeId": "54"},
            ],
        }
        res = diff_axtrees(prev, curr)
        self.assertEqual(res.metrics.added_count, 1)
        self.assertEqual(res.added[0].name, "Help")
        self.assertEqual(res.metrics.removed_count, 1)
        self.assertEqual(res.removed[0].name, "Delete")
        self.assertEqual(res.metrics.changed_count, 2)
        changed_names = {c.name: c.changes for c in res.changed}
        self.assertEqual(changed_names["Email"]["value"], {"from": "", "to": "a@b.com"})
        self.assertEqual(changed_names["Save"]["disabled"], {"from": True, "to": False})

    def test_duplicate_sibling_disambiguation(self) -> None:
        tree = {
            "role": "RootWebArea",
            "children": [
                {"role": "button", "name": "Edit", "disabled": False},
                {"role": "button", "name": "Edit", "disabled": True},
            ],
        }
        snaps, total = flatten_axtree(tree)
        self.assertEqual(total, 3)
        self.assertEqual(len(snaps), 2)

    def test_invalid_tree_raises(self) -> None:
        with self.assertRaises(AxTreeDiffError):
            flatten_axtree({"name": "no-role"})  # type: ignore[arg-type]

    def test_cli_demo_and_missing_pair(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--demo"])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["diff"]["metrics"]["changed_count"], 2)

        err = io.StringIO()
        with redirect_stderr(err):
            fail_code = main(["--prev-file", "only_one.json"])
        self.assertEqual(fail_code, 1)


if __name__ == "__main__":
    unittest.main()
