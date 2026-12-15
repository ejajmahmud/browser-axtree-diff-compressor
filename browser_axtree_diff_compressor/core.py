"""Core accessibility tree flattener, stable structural signature builder, and delta compressor."""
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple


INTERACTIVE_ROLES: FrozenSet[str] = frozenset(
    {
        "button",
        "link",
        "textbox",
        "searchbox",
        "checkbox",
        "radio",
        "combobox",
        "listbox",
        "option",
        "menuitem",
        "menuitemcheckbox",
        "menuitemradio",
        "tab",
        "switch",
        "slider",
        "spinbutton",
    }
)

TRACKED_FIELDS: Tuple[str, ...] = ("name", "value", "disabled", "checked", "expanded", "selected", "focused", "required")


class AxTreeDiffError(Exception):
    """Raised when an accessibility tree structure is invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class AxNodeSnapshot:
    """Normalized interactive AXTree node identified by stable ancestry signature."""

    signature: str
    role: str
    name: str
    role_path: str
    state: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "signature": self.signature,
            "role": self.role,
            "name": self.name,
            "role_path": self.role_path,
            "state": self.state,
        }


@dataclass(frozen=True)
class ChangedAxNode:
    """Field-level delta for an existing AXTree node."""

    signature: str
    role: str
    name: str
    changes: Dict[str, Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "signature": self.signature,
            "role": self.role,
            "name": self.name,
            "changes": self.changes,
        }


@dataclass(frozen=True)
class AxTreeDiffMetrics:
    """Compression and structural diff metrics."""

    prev_total_nodes: int
    curr_total_nodes: int
    curr_interactive_nodes: int
    added_count: int
    removed_count: int
    changed_count: int
    raw_chars: int
    diff_chars: int
    token_reduction_pct: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "prev_total_nodes": self.prev_total_nodes,
            "curr_total_nodes": self.curr_total_nodes,
            "curr_interactive_nodes": self.curr_interactive_nodes,
            "added_count": self.added_count,
            "removed_count": self.removed_count,
            "changed_count": self.changed_count,
            "raw_chars": self.raw_chars,
            "diff_chars": self.diff_chars,
            "token_reduction_pct": round(self.token_reduction_pct, 2),
        }


@dataclass(frozen=True)
class AxTreeDiffResult:
    """Compact structural diff between two consecutive AXTrees."""

    added: Tuple[AxNodeSnapshot, ...]
    removed: Tuple[AxNodeSnapshot, ...]
    changed: Tuple[ChangedAxNode, ...]
    metrics: AxTreeDiffMetrics

    def to_dict(self) -> Dict[str, Any]:
        return {
            "added": [a.to_dict() for a in self.added],
            "removed": [r.to_dict() for r in self.removed],
            "changed": [c.to_dict() for c in self.changed],
            "metrics": self.metrics.to_dict(),
        }


def flatten_axtree(
    tree: Dict[str, Any],
    roles_filter: Optional[Iterable[str]] = None,
    include_non_interactive: bool = False,
) -> Tuple[Dict[str, AxNodeSnapshot], int]:
    """Flatten an AXTree into a map of stable signature -> AxNodeSnapshot, ignoring volatile nodeIds."""
    if not isinstance(tree, dict) or "role" not in tree:
        raise AxTreeDiffError("INVALID_AXTREE", "AXTree root must be a dict containing a 'role' key.")

    allowed_roles = frozenset(r.lower() for r in roles_filter) if roles_filter is not None else INTERACTIVE_ROLES
    snapshots: Dict[str, AxNodeSnapshot] = {}
    seen_counts: Counter = Counter()
    total_nodes = 0

    def walk(node: Dict[str, Any], ancestry: Tuple[str, ...]) -> None:
        nonlocal total_nodes
        if not isinstance(node, dict):
            return
        total_nodes += 1
        role = str(node.get("role", "generic")).strip()
        role_lower = role.lower()
        name = str(node.get("name", "")).strip()
        path_tuple = ancestry + (role_lower,)

        if include_non_interactive or role_lower in allowed_roles:
            role_path = "/".join(path_tuple)
            base_key = f"{role_path}|{role_lower}|{name}"
            occ = seen_counts[base_key]
            seen_counts[base_key] += 1
            sig_digest = hashlib.sha1(f"{base_key}#{occ}".encode("utf-8")).hexdigest()[:12]
            sig = f"{role_lower}:{sig_digest}"

            state: Dict[str, Any] = {}
            for field_name in TRACKED_FIELDS:
                if field_name in node and node[field_name] is not None:
                    state[field_name] = node[field_name]
            snapshots[sig] = AxNodeSnapshot(
                signature=sig,
                role=role,
                name=name,
                role_path=role_path,
                state=state,
            )

        children = node.get("children") or []
        if isinstance(children, list):
            for ch in children:
                walk(ch, path_tuple)

    walk(tree, ())
    return snapshots, total_nodes


def diff_axtrees(
    prev_tree: Dict[str, Any],
    curr_tree: Dict[str, Any],
    roles_filter: Optional[Iterable[str]] = None,
    include_non_interactive: bool = False,
) -> AxTreeDiffResult:
    """Compute added, removed, and state-changed interactive nodes between two AXTrees."""
    prev_map, prev_total = flatten_axtree(prev_tree, roles_filter=roles_filter, include_non_interactive=include_non_interactive)
    curr_map, curr_total = flatten_axtree(curr_tree, roles_filter=roles_filter, include_non_interactive=include_non_interactive)

    prev_keys = set(prev_map.keys())
    curr_keys = set(curr_map.keys())

    added = tuple(curr_map[k] for k in sorted(curr_keys - prev_keys))
    removed = tuple(prev_map[k] for k in sorted(prev_keys - curr_keys))

    changed_list: List[ChangedAxNode] = []
    for k in sorted(prev_keys & curr_keys):
        old_n = prev_map[k]
        new_n = curr_map[k]
        if old_n.state != new_n.state:
            field_deltas: Dict[str, Dict[str, Any]] = {}
            all_fields = sorted(set(old_n.state.keys()) | set(new_n.state.keys()))
            for fname in all_fields:
                ov = old_n.state.get(fname)
                nv = new_n.state.get(fname)
                if ov != nv:
                    field_deltas[fname] = {"from": ov, "to": nv}
            changed_list.append(
                ChangedAxNode(
                    signature=k,
                    role=new_n.role,
                    name=new_n.name,
                    changes=field_deltas,
                )
            )

    raw_chars = max(1, len(json.dumps(curr_tree, separators=(",", ":"))))
    compact_payload = {
        "added": [a.to_dict() for a in added],
        "removed": [r.to_dict() for r in removed],
        "changed": [c.to_dict() for c in changed_list],
    }
    diff_chars = len(json.dumps(compact_payload, separators=(",", ":")))
    reduction = max(0.0, (1.0 - (diff_chars / float(raw_chars))) * 100.0)

    metrics = AxTreeDiffMetrics(
        prev_total_nodes=prev_total,
        curr_total_nodes=curr_total,
        curr_interactive_nodes=len(curr_map),
        added_count=len(added),
        removed_count=len(removed),
        changed_count=len(changed_list),
        raw_chars=raw_chars,
        diff_chars=diff_chars,
        token_reduction_pct=reduction,
    )

    return AxTreeDiffResult(
        added=added,
        removed=removed,
        changed=tuple(changed_list),
        metrics=metrics,
    )
