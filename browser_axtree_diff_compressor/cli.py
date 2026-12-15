"""CLI entrypoint for browser-axtree-diff-compressor."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import AxTreeDiffError, diff_axtrees


DEMO_PREV: Dict[str, Any] = {
    "role": "RootWebArea",
    "name": "Checkout",
    "nodeId": "1",
    "children": [
        {"role": "StaticText", "name": "Order Summary", "nodeId": "2"},
        {
            "role": "generic",
            "nodeId": "3",
            "children": [
                {"role": "textbox", "name": "Promo Code", "value": "", "nodeId": "4"},
                {"role": "button", "name": "Apply", "disabled": True, "nodeId": "5"},
                {"role": "button", "name": "Cancel", "disabled": False, "nodeId": "6"},
            ],
        },
    ],
}

DEMO_CURR: Dict[str, Any] = {
    "role": "RootWebArea",
    "name": "Checkout",
    "nodeId": "99",
    "children": [
        {"role": "StaticText", "name": "Order Summary", "nodeId": "100"},
        {
            "role": "generic",
            "nodeId": "101",
            "children": [
                {"role": "textbox", "name": "Promo Code", "value": "SAVE20", "nodeId": "102"},
                {"role": "button", "name": "Apply", "disabled": False, "nodeId": "103"},
                {"role": "link", "name": "View Terms", "nodeId": "104"},
            ],
        },
    ],
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="browser-axtree-diff-compressor",
        description="Compute compact structural diffs between consecutive browser accessibility trees.",
    )
    parser.add_argument("--prev-file", default=None, help="Path to previous AXTree JSON file")
    parser.add_argument("--curr-file", default=None, help="Path to current AXTree JSON file")
    parser.add_argument("--include-all", action="store_true", help="Include non-interactive nodes in diff")
    parser.add_argument("--demo", action="store_true", help="Run built-in AXTree diff compression demo")
    args = parser.parse_args(argv)

    try:
        if args.prev_file or args.curr_file:
            if not (args.prev_file and args.curr_file):
                raise AxTreeDiffError("MISSING_PAIR", "Both --prev-file and --curr-file must be provided together.")
            prev_tree = json.loads(Path(args.prev_file).read_text(encoding="utf-8"))
            curr_tree = json.loads(Path(args.curr_file).read_text(encoding="utf-8"))
        else:
            prev_tree = DEMO_PREV
            curr_tree = DEMO_CURR

        result = diff_axtrees(prev_tree, curr_tree, include_non_interactive=args.include_all)
        print(json.dumps({"status": "ok", "diff": result.to_dict()}, indent=2))
        return 0
    except (AxTreeDiffError, OSError, ValueError) as exc:
        code = getattr(exc, "code", "CLI_ERROR")
        print(json.dumps({"status": "error", "code": code, "message": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
