"""Browser AXTree Diff Compressor: stable signature accessibility tree structural differ."""
from .core import (
    INTERACTIVE_ROLES,
    AxNodeSnapshot,
    AxTreeDiffError,
    AxTreeDiffMetrics,
    AxTreeDiffResult,
    ChangedAxNode,
    diff_axtrees,
    flatten_axtree,
)

__version__ = "0.1.0"
__all__ = [
    "INTERACTIVE_ROLES",
    "AxNodeSnapshot",
    "AxTreeDiffError",
    "AxTreeDiffMetrics",
    "AxTreeDiffResult",
    "ChangedAxNode",
    "diff_axtrees",
    "flatten_axtree",
]
