import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import sync_workspace as s

class SyncTests(unittest.TestCase):
    def test_isolation_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"bad").symlink_to(root/"missing")
            def fake(*args):
                if args[0]=="clone":
                    Path(args[-1]).mkdir()
                    return ""
                if args[2:]==("rev-parse","--show-toplevel"):
                    return str(root/"good")
                if args[2:]==("remote","get-url","origin"):
                    return "https://github.com/shai-ar/good.git"
                if args[2:]==("rev-parse","HEAD"):
                    return "a"*40
                return ""
            with patch.object(s,"git",side_effect=fake):
                for _ in range(2):
                    result=s.sync(root,{"bad":"a"*40,"good":"a"*40})
                    self.assertEqual(result["bad"],{"error":"ValueError"})
                    self.assertEqual(result["good"],{"commit":"a"*40})
