"""Real regex, pinned Pydantic protocol DTOs and offline byte-level tokenization.

This exercises parser serialization, not the vLLM model engine or HTTP server.
"""
import ast
from functools import cached_property
import hashlib
import itertools
import json
import logging
from pathlib import Path
from typing import ClassVar, Literal
from types import MethodType, SimpleNamespace
import unittest
from urllib.request import urlopen

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator
import regex
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

import vllm_xlam_streaming as source
from xlam_complete_array import CompleteToolArray

BASE_REV = source.PINS["4-base-xlam_tool_parser.py"][1]
PROTOCOL_PINS = {
    "vllm/entrypoints/generate/base/protocol.py": "de8815afb2ba00e82f51c1f008786321f81a4fc3",
    "vllm/entrypoints/serve/engine/protocol.py": "ef1592199625882fc5906e3e3316be1d750b30c6",
    "vllm/tool_parsers/abstract_tool_parser.py": "642673507b750cf7b319587fd1ef58b440e7dbce",
    "vllm/parser/abstract_parser.py": "754362db68fb03b5a6926ae278e154097670d612",
}
IDS = itertools.count()


def tree(path):
    with urlopen(f"https://raw.githubusercontent.com/vllm-project/vllm/{BASE_REV}/{path}", timeout=20) as r:
        raw = r.read(2_000_001)
    if len(raw) > 2_000_000 or hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != PROTOCOL_PINS[path]:
        raise ValueError(f"Protocol blob mismatch: {path}")
    return ast.parse(raw)


def compile_nodes(nodes, env):
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    # Pydantic resolves type hints from the caller globals.
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, *nodes], type_ignores=[])),
                 "<verified upstream protocol AST>", "exec"), env)


def models_env():
    env = dict(globals(), logger=logging.getLogger("xlam-runtime"),
               make_tool_call_id=lambda: f"call-{next(IDS)}",
               random_uuid=lambda: f"id-{next(IDS)}", re=regex,
               _REMOVED_GUIDED_FIELDS=frozenset())
    engine = tree("vllm/entrypoints/serve/engine/protocol.py")
    base = next(n for n in engine.body if isinstance(n, ast.ClassDef) and n.name == "OpenAIBaseModel")
    compile_nodes([base], env)
    protocol = tree("vllm/entrypoints/generate/base/protocol.py")
    names = {"FunctionCall", "ToolCall", "DeltaFunctionCall", "DeltaToolCall", "DeltaMessage",
             "ExtractedToolCallInformation"}
    nodes = [n for n in protocol.body if isinstance(n, ast.ClassDef) and n.name in names]
    assert {n.name for n in nodes} == names
    # Export into this module namespace for Pydantic's forward-ref evaluation.
    compile_nodes(nodes, env)
    for name in names:
        env[name].model_rebuild(_types_namespace=env)
    parser = tree("vllm/tool_parsers/abstract_tool_parser.py")
    node = next(n for n in parser.body if isinstance(n, ast.ClassDef) and n.name == "ToolParser")
    node.body = [n for n in node.body if isinstance(n, ast.FunctionDef)
                 and n.name in {"__init__", "vocab", "get_remaining_unstreamed_args"}]
    compile_nodes([node], env)
    delegating = tree("vllm/parser/abstract_parser.py")
    cls = next(n for n in delegating.body if isinstance(n, ast.ClassDef)
               and n.name == "DelegatingParser")
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)
               and n.name in {"_append_unstreamed_tool_args", "finalize_generation"}]
    assert {n.name for n in methods} == {"_append_unstreamed_tool_args", "finalize_generation"}
    compile_nodes(methods, env)
    return env


def tokenizer(text):
    tok = Tokenizer(models.BPE(unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    tok.train_from_iterator([text], trainers.BpeTrainer(
        vocab_size=256, initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        special_tokens=["[UNK]"], show_progress=False))
    return tok


def stream(variant, text, lengths, env, *, finalize=False):
    tok = tokenizer(text)
    ids = tok.encode(text).ids
    assert tok.decode(ids) == text
    node = next(n for n in source.source(f"4-{variant}-xlam_tool_parser.py").body
                if isinstance(n, ast.ClassDef) and n.name == "xLAMToolParser")
    ns = dict(env)
    compile_nodes([node], ns)
    parser = ns["xLAMToolParser"](tok)
    assert parser.vocab == tok.get_vocab()
    last, offset = "", 0
    names, args = {}, {}
    for count in lengths + [len(ids)]:
        end = min(offset+count, len(ids))
        if end == offset:
            continue
        current = tok.decode(ids[:end])
        assert current.startswith(last)
        delta = parser.extract_tool_calls_streaming(last, current, current[len(last):],
                    ids[:offset], ids[:end], ids[offset:end], None)
        if finalize and end == len(ids):
            # Real pinned DelegatingParser methods; only unrelated context is stubbed.
            delegate = SimpleNamespace(_tool_parser=parser, _reasoning_parser=None)
            delegate._append_unstreamed_tool_args = MethodType(ns["_append_unstreamed_tool_args"], delegate)
            delta = ns["finalize_generation"](delegate, delta, None, SimpleNamespace(reasoning_ended=True))
        if delta:
            # Exercise actual OpenAI protocol JSON serializer and validator.
            wire = delta.model_dump_json(exclude_none=True)
            data = ns["DeltaMessage"].model_validate_json(wire)
            for call in data.tool_calls:
                f = call.function
                if f is None:
                    continue
                if f.name:
                    assert call.index not in names
                    names[call.index] = f.name
                if f.arguments:
                    args[call.index] = args.get(call.index, "") + f.arguments
        last, offset = current, end
    return names, args


class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = models_env()

    def test_real_protocol_single_delta_baseline_and_candidate(self):
        text = '[{"name":"f","arguments":{"a":1}}]'
        self.assertEqual(stream("base", text, [], self.env), ({0: "f"}, {}))
        names, args = stream("candidate", text, [], self.env)
        self.assertEqual(names, {0: "f"})
        self.assertEqual(json.loads(args[0]), {"a": 1})

    def test_real_tokenizer_multiple_deltas(self):
        text = '[{"name":"f","arguments":{"a":1}}]'
        # Byte-level tokenizer yields genuine token IDs, not empty placeholders.
        split = len(tokenizer(text).encode('[{"name":"f","arguments":').ids)
        names, args = stream("candidate", text, [split], self.env)
        self.assertEqual(names, {0: "f"})
        self.assertEqual(json.loads(args[0]), {"a": 1})

    @unittest.expectedFailure
    def test_candidate_gap_multiple_complete_calls_in_one_delta(self):
        text = '[{"name":"f","arguments":{"a":1.5}},{"name":"g","arguments":{}}]'
        names,args = stream("candidate", text, [], self.env)
        self.assertEqual(names, {0:"f", 1:"g"})
        self.assertEqual({i:json.loads(v) for i,v in args.items()}, {0:{"a":1.5},1:{}})

    def test_repaired_native_incremental_mixed_arguments(self):
        # The candidate's historical expected failure remains a negative control.
        # Verify the overlay with actual token IDs and DTO serialization, not
        # the completed-array fallback.
        texts = [
            '[{"name":"f","arguments":{"a":1.5}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{}},{"name":"h","arguments":{"b":2}}]',
            '[{"name":"f","arguments":{"a":1}},{"name":"g","arguments":{ }}]',
        ]
        for text in texts:
            expected = json.loads(text)
            size = len(tokenizer(text).encode(text).ids)
            for width in (1, 2, 7, size):
                with self.subTest(text=text, width=width):
                    names, args = stream("repaired", text, [width] * (size // width), self.env)
                    self.assertEqual(names, {i: c["name"] for i, c in enumerate(expected)})
                    self.assertEqual({i: json.loads(v) for i, v in args.items()},
                                     {i: c["arguments"] for i, c in enumerate(expected)})

    def test_native_finalization_does_not_duplicate_complete_arguments(self):
        text = '[{"name":"f","arguments":{"a":1}}]'
        names, args = stream("candidate", text, [], self.env, finalize=True)
        self.assertEqual(names, {0: "f"})
        with self.assertRaises(json.JSONDecodeError):
            json.loads(args[0])
        for text in (
            '[{"name":"f","arguments":{"a":1}}]',
            '[{"name":"f","arguments":{"a":1}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]',
        ):
            expected = json.loads(text)
            size = len(tokenizer(text).encode(text).ids)
            for width in (1, 2, 7, size):
                with self.subTest(text=text, width=width):
                    names, args = stream("repaired", text, [width] * (size // width),
                                         self.env, finalize=True)
                    self.assertEqual(names, {i: c["name"] for i, c in enumerate(expected)})
                    self.assertEqual({i: json.loads(v) for i, v in args.items()},
                                     {i: c["arguments"] for i, c in enumerate(expected)})

    def test_real_protocol_parallel_in_separate_deltas(self):
        chunks = ['```json\n[{"name":"f","arguments":', '{"a":1.50}', "}",
                  ',{"name":"g","arguments":{"b":2}}]', "\n", "```"]
        text = "".join(chunks)
        tok = tokenizer(text)
        lengths = [len(tok.encode(chunk).ids) for chunk in chunks]
        names, args = stream("candidate", text, lengths, self.env)
        self.assertEqual(names, {0: "f", 1: "g"})
        self.assertEqual({i: json.loads(v) for i,v in args.items()}, {0: {"a": 1.5}, 1: {"b": 2}})

    def test_real_protocol_empty_single_call(self):
        text = '<tool_call>[{"name":"f","arguments":{}}]</tool_call>'
        names, args = stream("candidate", text, [], self.env)
        self.assertEqual(names, {0: "f"})
        self.assertEqual(json.loads(args[0]), {})

    def test_current_upstream_matches_original_base_gap(self):
        text = '[{"name":"f","arguments":{"a":1}}]'
        self.assertEqual(stream("upstream", text, [], self.env), ({0: "f"}, {}))

    def test_completed_array_fallback_actual_protocol_deltas(self):
        text = '[{"name":"f","arguments":{"deep":{"x":"}"}}},{"name":"g","arguments":{}}]'
        tok = tokenizer(text)
        ids = tok.encode(text).ids
        for width in (1, 7, len(ids)):
            with self.subTest(width=width):
                buf = CompleteToolArray()
                prev = ""
                for end in range(width, len(ids)+width, width):
                    current = tok.decode(ids[:min(end, len(ids))])
                    self.assertTrue(current.startswith(prev))
                    self.assertIsNone(buf.feed(current[len(prev):]))
                    prev = current
                calls = buf.finish()
                DeltaMessage = self.env["DeltaMessage"]
                DeltaToolCall = self.env["DeltaToolCall"]
                DeltaFunctionCall = self.env["DeltaFunctionCall"]
                message = DeltaMessage(tool_calls=[
                    DeltaToolCall(index=i, id=f"fallback-{i}", type="function",
                                  function=DeltaFunctionCall(name=name, arguments=args))
                    for i,(name,args) in enumerate(calls)])
                parsed = DeltaMessage.model_validate_json(message.model_dump_json(exclude_none=True))
                self.assertEqual([(call.index, call.function.name, json.loads(call.function.arguments))
                                  for call in parsed.tool_calls],
                                 [(0,"f",{"deep":{"x":"}"}}),(1,"g",{})])


if __name__ == "__main__":
    unittest.main()
