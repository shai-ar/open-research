"""Repository-discovered wrapper for SQLite handle authority controls."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "mcp_stateless"))
from test_sqlite_handle_authority import SQLiteHandleAuthorityTests


if __name__ == "__main__":
    import unittest
    unittest.main(verbosity=2)
