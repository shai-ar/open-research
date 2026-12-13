"""Pinned-source regression for Ray #68973. Run with Python 3.10+ and network."""
import hashlib
import unittest
import urllib.request
from unittest.mock import patch
from types import ModuleType

URL = "https://raw.githubusercontent.com/ray-project/ray/06565464ef203818cebf05d1cba349473d38d015/python/ray/_common/retry.py"
BLOB = "cdfc002922765060ba40958aaebbf296364c662f"
OLD = "min(2**i, max_backoff_s) * (random.uniform(0.8, 1.2))"
NEW = "min(min(2**i, max_backoff_s) * random.uniform(0.8, 1.2), max_backoff_s)"

def load():
    with urllib.request.urlopen(URL, timeout=20) as response:
        raw = response.read(100000)
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == BLOB
    source = raw.decode()
    assert source.count(OLD) == 1
    return source

def delays(source, jitter):
    module = ModuleType("retry_under_test")
    exec(compile(source, URL, "exec"), module.__dict__)
    def fail():
        raise RuntimeError("temporary")
    with patch.object(module.random, "uniform", return_value=jitter), patch.object(module.time, "sleep") as sleep:
        try:
            module.call_with_retry(fail, "test", max_attempts=3, max_backoff_s=2)
        except RuntimeError:
            pass
        return [c.args[0] for c in sleep.call_args_list]

class Regression(unittest.TestCase):
    def test_baseline_and_candidate(self):
        source = load()
        self.assertEqual(delays(source, 1.2), [1.2, 2.4])
        fixed = source.replace(OLD, NEW)
        self.assertEqual(delays(fixed, 1.2), [1.2, 2])
        self.assertEqual(delays(fixed, 0.8), [0.8, 1.6])
        self.assertEqual(delays(fixed, 1.0), [1.0, 2.0])

if __name__ == "__main__":
    unittest.main()
