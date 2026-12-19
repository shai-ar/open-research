"""Pinned-source reader-boundary regression for Ray #68908 (no Ray runtime)."""
from __future__ import annotations
import ast
import builtins
import copy
import hashlib
import os
from pathlib import Path
import unittest
from types import SimpleNamespace
from urllib.request import urlopen

REVISION = "fcbcb108eb88200cc4a272755006dcfa17de09d4"
BLOB = "319c4968353b0f2e6fecb1e58156a390b0de987f"
URL = f"https://raw.githubusercontent.com/ray-project/ray/{REVISION}/python/ray/data/read_api.py"
GUARD = "if not isinstance(include_paths, bool):\n    raise TypeError('include_paths must be a bool')"


def load():
    local = os.environ.get("RAY_READ_API_SOURCE")
    if local:
        raw = Path(local).read_bytes()
    else:
        with urlopen(URL, timeout=20) as response:
            raw = response.read(500000)
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != BLOB:
        raise ValueError("Pinned read_api.py blob mismatch")
    tree = ast.parse(raw.decode())
    result = {node.name: node for node in tree.body
              if isinstance(node, ast.FunctionDef) and node.name in ("read_csv", "read_json")}
    if set(result) != {"read_csv", "read_json"}:
        raise AssertionError("Reader source missing")
    return result


def build_reader(node, fixed, v2):
    """Execute the actual reader body, with datasource construction as the seam."""
    reader = copy.deepcopy(node)
    reader.decorator_list = []
    if fixed:
        reader.body[1:1] = ast.parse(GUARD).body  # immediately after real docstring
    calls = []

    def data(kind):
        def construct(*args, **kwargs):
            calls.append((kind, kwargs["include_paths"]))
            return (kind, kwargs["include_paths"])
        return construct

    csv_v2 = SimpleNamespace(CSV_V2_ARGS=set(), CsvDatasourceV2=data("csv-v2"))
    json_v2 = SimpleNamespace(JSON_V2_ARGS=set(), JsonDatasourceV2=data("json-v2"))
    context = SimpleNamespace(get_current=lambda: SimpleNamespace(
        use_datasource_v2=v2, target_max_block_size=1024))
    def controlled_import(name, *args, **kwargs):
        modules = {
            "ray.data._internal.datasource_v2.formats.csv.csv_datasource_v2": csv_v2,
            "ray.data._internal.datasource_v2.formats.json.json_datasource_v2": json_v2,
        }
        if name in modules:
            return modules[name]
        raise AssertionError("Unexpected reader dependency: " + name)
    namespace = {
        "__builtins__": {**vars(builtins), "__import__": controlled_import},
        "Partitioning": lambda _: None,
        "JSON_FILE_EXTENSIONS": None,
        "DataContext": context,
        "DefaultFileMetadataProvider": lambda: None,
        "ray": SimpleNamespace(data=SimpleNamespace(context=SimpleNamespace(DataContext=context))),
        "CSVDatasource": data("csv-v1"),
        "ArrowJSONDatasource": data("json-v1-arrow"),
        "PandasJSONDatasource": data("json-v1-pandas"),
        "read_datasource": lambda datasource, **_: datasource,
        "_read_datasource_v2": lambda datasource, **_: datasource,
        "_get_num_output_blocks": lambda *_: None,
    }
    module = ast.fix_missing_locations(ast.Module(body=[reader], type_ignores=[]))
    exec(compile(module, URL, "exec"), namespace)
    return namespace[reader.name], calls


class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readers = load()

    def cases(self):
        for name, node in self.readers.items():
            for v2 in (False, True):
                for kwargs in ([{}, {"lines": True}] if name == "read_json" else [{}]):
                    yield name, node, v2, kwargs

    def test_pinned_baseline_forwards_unsupported_strings(self):
        for name, node, v2, kwargs in self.cases():
            for value in ("src", ""):
                with self.subTest(name=name, v2=v2, kwargs=kwargs, value=value):
                    reader, calls = build_reader(node, False, v2)
                    result = reader("example", include_paths=value, **kwargs)
                    self.assertEqual(result[1], value)
                    self.assertEqual(calls, [result])

    def test_candidate_rejects_before_datasource_selection(self):
        for name, node, v2, kwargs in self.cases():
            for value in ("src", "", None, 0, 1, [], {}):
                with self.subTest(name=name, v2=v2, kwargs=kwargs, value=value):
                    reader, calls = build_reader(node, True, v2)
                    with self.assertRaisesRegex(TypeError, "include_paths must be a bool"):
                        reader("example", include_paths=value, **kwargs)
                    self.assertEqual(calls, [])

    def test_booleans_and_datasource_routing_unchanged(self):
        for name, node, v2, kwargs in self.cases():
            for value in (True, False):
                with self.subTest(name=name, v2=v2, kwargs=kwargs, value=value):
                    baseline, before = build_reader(node, False, v2)
                    fixed, after = build_reader(node, True, v2)
                    self.assertEqual(baseline("example", include_paths=value, **kwargs),
                                     fixed("example", include_paths=value, **kwargs))
                    self.assertEqual(before, after)
                    expected = (
                        "csv-v2" if v2 else "csv-v1"
                    ) if name == "read_csv" else (
                        "json-v2" if v2 else
                        "json-v1-pandas" if kwargs.get("lines") else "json-v1-arrow"
                    )
                    self.assertEqual(before, [(expected, value)])
                    self.assertEqual(after, [(expected, value)])


if __name__ == "__main__":
    unittest.main()
