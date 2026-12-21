"""Pinned-source xLAM parser streaming boundary comparison, no model runtime."""
from __future__ import annotations

import argparse
import ast
from functools import lru_cache
import hashlib
import itertools
import json
import logging
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from xlam_candidate_repair import repair_empty_argument_lookup

PATH = "vllm/tool_parsers/xlam_tool_parser.py"
PINS = {
    "4-upstream-xlam_tool_parser.py": ("vllm-project/vllm", "f943c94721223f4f11613370a8c01f832943f471", "d2184dc6be87c5d75cfc3996cb7659d0b3a1d850"),
    "4-base-xlam_tool_parser.py": ("vllm-project/vllm", "61fffbc9c81d802c8c0b61cc647f5291e6f59f5f", "d2184dc6be87c5d75cfc3996cb7659d0b3a1d850"),
    "4-candidate-xlam_tool_parser.py": ("lingquan11/vllm", "7f10f81f1638787d0f270477c1572d8c3183c0ca", "304c5393da89e63bc3f75e01e308a9bdfd5c23ed"),
}
SOURCE_DIR = None


@lru_cache(maxsize=len(PINS))
def verified_source_bytes(name, source_dir):
    """Fetch and hash a pinned blob once per process; never cache mutable ASTs."""
    repo, rev, expected = PINS[name]
    if source_dir is None:
        with urlopen(f"https://raw.githubusercontent.com/{repo}/{rev}/{PATH}", timeout=20) as response:
            data = response.read(2_000_001)
    else:
        data = (source_dir / name).read_bytes()
    actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) > 2_000_000 or actual != expected:
        raise ValueError(f"{name}: source size or blob mismatch")
    return data


def source(name):
    repaired = name == "4-repaired-xlam_tool_parser.py"
    if repaired:
        name = "4-candidate-xlam_tool_parser.py"
    tree = ast.parse(verified_source_bytes(name, SOURCE_DIR))
    return repair_empty_argument_lookup(tree) if repaired else tree


class ToolParser:
    def __init__(self, tokenizer, tools):
        self.tokenizer = tokenizer
        self.tools = tools
        self.streamed_args_for_tool = []


class Message(SimpleNamespace):
    def __init__(self, **kwargs):
        super().__init__(tool_calls=None, content=None)
        self.__dict__.update(kwargs)


class Function(SimpleNamespace):
    def model_dump(self, exclude_none=False):
        return {k: v for k, v in vars(self).items() if v is not None or not exclude_none}


def load_parser(name):
    tree = source(name)
    nodes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "xLAMToolParser"]
    if len(nodes) != 1:
        raise ValueError("unexpected parser class")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    ids = itertools.count()
    env = {"ToolParser": ToolParser, "json": json, "re": re,
           "DeltaMessage": Message, "DeltaToolCall": SimpleNamespace,
           "DeltaFunctionCall": Function, "ExtractedToolCallInformation": Message,
           "FunctionCall": Function, "ToolCall": SimpleNamespace,
           "make_tool_call_id": lambda: f"test-{next(ids)}",
           "random_uuid": lambda: f"test-{next(ids)}",
           "logger": logging.getLogger("xlam-contract")}
    # Real unmodified class. On this ASCII regex subset the standard
    # library re API is the controlled replacement for third-party regex.
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, *nodes], type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)
    return env["xLAMToolParser"](None)


def compare(name, chunks):
    parser = load_parser(name)
    prev = ""
    names, args = {}, {}
    for chunk in chunks:
        current = prev + chunk
        delta = parser.extract_tool_calls_streaming(prev, current, chunk, [], [], [], None)
        if delta:
            for call in delta.tool_calls or []:
                f = call.function
                if f.get("name"):
                    if call.index in names:
                        raise AssertionError("duplicate streamed name")
                    names[call.index] = f["name"]
                if f.get("arguments"):
                    args[call.index] = args.get(call.index, "") + f["arguments"]
        prev = current
    return names, args


class StreamingContract(unittest.TestCase):
    def check_repaired(self, chunks, expected):
        base = compare("4-base-xlam_tool_parser.py", chunks)
        candidate = compare("4-candidate-xlam_tool_parser.py", chunks)
        names, args = candidate
        self.assertEqual(names, {i: name for i, (name, _) in enumerate(expected)})
        self.assertEqual({i: json.loads(value) for i, value in args.items()},
                         {i: value for i, (_, value) in enumerate(expected)})
        return base

    def test_completed_in_one_delta(self):
        names, args = self.check_repaired(['[{"name":"f","arguments":{"a":1}}]'], [("f", {"a": 1})])
        self.assertEqual(names, {0: "f"})
        self.assertEqual(args, {})

    def test_completed_in_two_deltas(self):
        names, args = self.check_repaired(['[{"name":"f","arguments":', '{"a":1}}]'], [("f", {"a": 1})])
        self.assertEqual(names, {0: "f"})
        self.assertEqual(args, {0: "{"})
        with self.assertRaises(json.JSONDecodeError):
            json.loads(args[0])

    def test_parallel_compact_arguments(self):
        chunks = ['```json\n[{"name":"f","arguments":', '{"a":1.50}', "}",
                  ',{"name":"g","arguments":{"b":2}}]', "\n", "```"]
        self.check_repaired(chunks, [("f", {"a": 1.5}), ("g", {"b": 2})])

    def test_wrapped_empty_arguments(self):
        self.check_repaired(['<tool_call>[{"name":"f","arguments":{}}]</tool_call>'], [("f", {})])

    def test_source_cache_verifies_once_and_isolates_overlay(self):
        name = "4-candidate-xlam_tool_parser.py"
        raw = verified_source_bytes(name, SOURCE_DIR)
        verified_source_bytes.cache_clear()
        import io
        try:
            with (patch(__name__ + ".SOURCE_DIR", None),
                  patch(__name__ + ".urlopen", side_effect=lambda *a, **k: io.BytesIO(raw)) as fetch):
                repaired = source("4-repaired-xlam_tool_parser.py")
                original = source(name)
                again = source(name)
                self.assertEqual(fetch.call_count, 1)
                self.assertIsNot(original, again)
                self.assertEqual(ast.dump(original), ast.dump(again))
                self.assertNotEqual(ast.dump(repaired), ast.dump(original))
            verified_source_bytes.cache_clear()
            with patch(__name__ + ".urlopen", side_effect=lambda *a, **k: io.BytesIO(b"wrong")) as fetch:
                for _ in range(2):
                    with self.assertRaisesRegex(ValueError, "blob mismatch"):
                        verified_source_bytes(name, None)
                self.assertEqual(fetch.call_count, 2)  # corrupt bytes never enter the cache
        finally:
            verified_source_bytes.cache_clear()

    def test_repaired_parser_updates_native_finalizer_ledger(self):
        text = '[{"name":"f","arguments":{"a":1}},{"name":"g","arguments":{}}]'
        parser = load_parser("4-repaired-xlam_tool_parser.py")
        parser.extract_tool_calls_streaming("", text, text, [], [], [], None)
        self.assertIs(parser.streamed_args, parser.streamed_args_for_tool)
        self.assertEqual([json.loads(v) for v in parser.streamed_args_for_tool], [{"a": 1}, {}])

    def test_global_empty_lookup_negative_control(self):
        cases = [
            ('[{"name":"f","arguments":{"a":1.5}},{"name":"g","arguments":{}}]',
             ({0: "f"}, {0: "{}"})),
            ('[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]',
             ({0: "f", 1: "g"}, {0: "{}", 1: "{}"})),
        ]
        for text, broken in cases:
            with self.subTest(text=text):
                self.assertEqual(compare("4-candidate-xlam_tool_parser.py", [text]), broken)

    def test_repaired_mixed_empty_arguments_across_chunk_boundaries(self):
        cases = [
            '[{"name":"f","arguments":{"a":1.5}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{}},{"name":"h","arguments":{"b":2}}]',
            '[{"name":"f","arguments":{"a":1}},{"name":"g","arguments":{ }}]',
        ]
        for text in cases:
            wanted = json.loads(text)
            expected = ({i: c["name"] for i, c in enumerate(wanted)},
                        {i: c["arguments"] for i, c in enumerate(wanted)})
            chunkings = [[text[:i], text[i:]] for i in range(len(text) + 1)]
            chunkings += [[text[i:i + width] for i in range(0, len(text), width)]
                          for width in range(1, len(text) + 1)]
            for chunks in chunkings:
                with self.subTest(text=text, chunks=chunks):
                    names, args = compare("4-repaired-xlam_tool_parser.py", chunks)
                    self.assertEqual((names, {i: json.loads(v) for i, v in args.items()}), expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
