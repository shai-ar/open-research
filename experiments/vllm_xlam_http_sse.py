"""Pinned vLLM chat-stream methods over real localhost HTTP/SSE.

No model weights or GPU. The request and engine outputs are synthetic fixtures;
the router body, stream processor, delegating parser, response DTOs, SSE
generator and supplied xLAM parser class are extracted from verified blobs.
The localhost app does not load the full vLLM installation or middleware.
"""
from __future__ import annotations

import argparse
import ast
import asyncio
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
import hashlib
import itertools
import json
import logging
from pathlib import Path
import re
import socket
import time
from types import SimpleNamespace
from typing import Any, ClassVar, Literal, NamedTuple
import unittest
from urllib.request import urlopen

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_serializer, model_validator

import vllm_xlam_streaming as source
from xlam_structural_stream import structural_parser_class, structural_processor_class

BASE_REV = source.PINS["4-base-xlam_tool_parser.py"][1]
PINS = {
    "vllm/entrypoints/generate/base/protocol.py": "de8815afb2ba00e82f51c1f008786321f81a4fc3",
    "vllm/entrypoints/serve/engine/protocol.py": "ef1592199625882fc5906e3e3316be1d750b30c6",
    "vllm/entrypoints/openai/chat_completion/protocol.py": "153a391ddfd6010603bb4739ee7b0abe8439e662",
    "vllm/entrypoints/openai/chat_completion/stream_processor.py": "4e90b273609fbe5d97adeb5dc28e6a19322792cf",
    "vllm/entrypoints/openai/chat_completion/message_assembly.py": "4185aae73d68e105b785518b1b7a7b34e9367026",
    "vllm/entrypoints/serve/utils/tool_calls_utils.py": "a6275f1e635871769f3a69bdd73cc43bc1e25fa9",
    "vllm/entrypoints/openai/chat_completion/serving.py": "ffe218e37b41a4bc9013c2fa081ae761fb3a57e9",
    "vllm/entrypoints/serve/utils/api_utils.py": "bbc474bbc67def90147cfc638a24d575815fadd0",
    "vllm/outputs.py": "908a61c00256bfe490485a133163a1e926fd900b",
    "vllm/entrypoints/generate/base/serving.py": "5f5b458a4f3f67a160ccd792c8307addf11a0501",
    "vllm/entrypoints/openai/chat_completion/api_router.py": "ce9decd694bb4542df5005d9f44f7e0ad608a627",
    "vllm/entrypoints/serve/utils/sse_keep_alive.py": "9904b762a57e5ed23bf1eb9d6987eb31fdf09aa2",
    "vllm/tool_parsers/abstract_tool_parser.py": "642673507b750cf7b319587fd1ef58b440e7dbce",
    "vllm/parser/abstract_parser.py": "754362db68fb03b5a6926ae278e154097670d612",
}
TOKENIZER_REV = "a0efe39a575ef33d1d233cb2e799ae053b636c0e"
TOKENIZER_SHA256 = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"
TOKENIZER_URL = f"https://huggingface.co/Salesforce/Llama-xLAM-2-8b-fc-r/resolve/{TOKENIZER_REV}/tokenizer.json"
SOURCE_DIR = None
ASCII_SMOKE = False
IDS = itertools.count()
logger = logging.getLogger("xlam-sse")


@lru_cache(maxsize=len(PINS))
def verified_bytes(path):
    if SOURCE_DIR is None:
        with urlopen(f"https://raw.githubusercontent.com/vllm-project/vllm/{BASE_REV}/{path}", timeout=20) as r:
            raw = r.read(2_000_001)
    else:
        raw = (SOURCE_DIR / path).read_bytes()
    if len(raw) > 2_000_000 or hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != PINS[path]:
        raise ValueError(f"source mismatch: {path}")
    return raw


def nodes(path, names):
    found = [n for n in ast.parse(verified_bytes(path)).body if getattr(n, "name", None) in names]
    if {n.name for n in found} != set(names):
        raise ValueError(f"missing nodes from {path}: {set(names)-{n.name for n in found}}")
    return found


def run_nodes(env, selected):
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, *selected], type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)


def methods(cls, names, attributes=()):
    kept = []
    for n in cls.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names:
            kept.append(n)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id in attributes:
            kept.append(n)
        elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in attributes for t in n.targets):
            kept.append(n)
    if {n.name for n in kept if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))} != set(names):
        raise ValueError(f"missing methods in {cls.name}")
    cls.body = kept
    return cls


class FixtureRequest(BaseModel):
    # Synthetic engine control fields, not OpenAI API's public request schema.
    output: str = Field(max_length=8192)
    width: int = Field(default=1, ge=1, le=8192)
    variant: Literal["base", "candidate", "repaired", "structural"] = "repaired"
    finish: Literal["stop", "length", "error"] = "stop"
    tool_choice: Literal["auto", "none"] = "auto"
    parallel_tool_calls: bool = True
    include_reasoning: bool = False
    tools: list[dict] = Field(default_factory=lambda: [{"type":"function"}])
    n: int = 1
    stream_options: Any = None
    return_prompt_text: bool = False
    return_token_ids: bool = False
    return_weight_versions: bool = False
    echo: bool = False
    logprobs: bool = False


class Unused:
    """Sentinel for unrelated optional parser types not invoked by these cases."""
    def __init__(self, *args, **kwargs):
        raise AssertionError("unrelated path unexpectedly exercised")


class GenerationError(Exception):
    status_code = 500


def model_tokenizer():
    if ASCII_SMOKE:
        class AsciiTokenizer:
            def encode(self, text, **kwargs):
                return SimpleNamespace(ids=[ord(c) for c in text])
            def decode(self, ids, **kwargs):
                return "".join(chr(i) for i in ids)
            def get_vocab(self):
                return {chr(i): i for i in range(128)}
        print("Tokenizer: explicitly requested local ASCII smoke fixture")
        return AsciiTokenizer()
    from tokenizers import Tokenizer
    with urlopen(TOKENIZER_URL, timeout=60) as r:
        raw = r.read(20_000_001)
    if len(raw) > 20_000_000 or hashlib.sha256(raw).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("model tokenizer checksum mismatch")
    print(f"Verified Salesforce xLAM tokenizer {TOKENIZER_REV}, SHA256 {TOKENIZER_SHA256}")
    return Tokenizer.from_str(raw.decode("utf-8"))


def build_env():
    if ASCII_SMOKE:
        regex = re
    else:
        import regex
    env = dict(globals(), re=regex, random_uuid=lambda: f"id-{next(IDS)}",
               make_tool_call_id=lambda **kw: f"call-{next(IDS)}",
               _REMOVED_GUIDED_FIELDS=frozenset(), ChatCompletionRequest=FixtureRequest,
               RequiredToolCallScanner=list, ParserEngineToolAdapter=Unused,
               ToolChoiceFunction=Unused, ToolChoiceCustom=Unused,
               record_tool_parser_invocation=lambda **kw: None,
               untracked_list=list, as_list=list)
    engine = "vllm/entrypoints/serve/engine/protocol.py"
    run_nodes(env, nodes(engine, {"OpenAIBaseModel","ErrorInfo","ErrorResponse",
                                 "PromptTokenUsageInfo","CompletionTokenUsageInfo","UsageInfo"}))
    gen = "vllm/entrypoints/generate/base/protocol.py"
    run_nodes(env, nodes(gen, {"SpeculativeDecodingMetrics","PerRequestMetrics","RequestResponseMetadata",
                              "StreamOptions","FunctionCall","ToolCall","DeltaFunctionCall","DeltaToolCall",
                              "DeltaMessage","ExtractedToolCallInformation"}))
    # Actual engine output containers; no inference is invoked.
    run_nodes(env, nodes("vllm/outputs.py", {"WeightVersionSpan","CompletionOutput","RequestOutput"}))
    chat = "vllm/entrypoints/openai/chat_completion/"
    run_nodes(env, nodes(chat+"protocol.py", {"ChatCompletionLogProb","ChatCompletionLogProbsContent",
                                              "ChatCompletionLogProbs","ChatCompletionResponseStreamChoice",
                                              "ChatCompletionStreamResponse","ChatCompletionNamedFunction",
                                              "ChatCompletionNamedToolChoiceParam"}))
    for value in tuple(env.values()):
        if isinstance(value, type) and issubclass(value, BaseModel) and value.__name__ not in {"BaseModel","FixtureRequest"}:
            value.model_rebuild(_types_namespace=env)
    tool = nodes("vllm/tool_parsers/abstract_tool_parser.py", {"ToolParser"})[0]
    run_nodes(env, [methods(tool, {"__init__","vocab","get_remaining_unstreamed_args"},
                            {"supports_required_and_named","engine_based_streaming"})])
    abstract = "vllm/parser/abstract_parser.py"
    state, parser, delegate = nodes(abstract, {"StreamState","Parser","DelegatingParser"})
    run_nodes(env, [state, methods(parser, {"__init__","_initialize_history_tool_call_cnt"},
                                  {"tool_parser_cls","reasoning_parser_cls"}),
                    methods(delegate, {"parse_delta","set_prompt_token_ids","is_reasoning_end",
                            "_in_reasoning_phase","_in_tool_call_phase","extract_reasoning_streaming",
                            "_is_reasoning_end_streaming","_extract_content_ids","extract_tool_calls_streaming",
                            "_extract_tool_calls_streaming","_append_unstreamed_tool_args",
                            "finalize_generation","_flush_engine_parsers"})])
    run_nodes(env, nodes(chat+"message_assembly.py", {"keeps_tool_calls","_forces_tool_calls"}))
    run_nodes(env, nodes("vllm/entrypoints/serve/utils/tool_calls_utils.py",
                         {"maybe_filter_parallel_tool_calls","resolve_finish_reason"}))
    run_nodes(env, nodes(chat+"stream_processor.py", {"ChatStreamStep","ChatStreamProcessor"}))
    env["ChatStreamProcessor"]=structural_processor_class(env["ChatStreamProcessor"])
    run_nodes(env, nodes("vllm/entrypoints/serve/utils/api_utils.py", {"should_include_usage"}))
    run_nodes(env, nodes("vllm/entrypoints/generate/base/serving.py", {"build_spec_decoding_metrics"}))
    serving = nodes(chat+"serving.py", {"OpenAIServingChat"})[0]
    run_nodes(env, [n for n in serving.body if isinstance(n, ast.AsyncFunctionDef)
                    and n.name in {"chat_completion_stream_generator","chat_completion_stream_generator_raw"}])
    base = nodes("vllm/entrypoints/generate/base/serving.py", {"GenerateBaseServing"})[0]
    run_nodes(env, [n for n in base.body if isinstance(n, ast.FunctionDef) and n.name=="_raise_if_error"])
    run_nodes(env, nodes("vllm/entrypoints/serve/utils/sse_keep_alive.py", {"with_sse_keep_alive"}))
    # Route body and StreamingResponse are upstream; request validation and
    # unrelated load/cancellation/metrics decorators are deliberately excluded.
    route = nodes(chat+"api_router.py", {"chat","create_chat_completion"})
    for n in route:
        n.decorator_list = []
    env.update(ENDPOINT_LOAD_METRICS_FORMAT_HEADER_LABEL="endpoint-load-metrics-format",
               ChatCompletionResponse=Unused)
    run_nodes(env, route)
    return env


def chunks(tok, text, width):
    ids = tok.encode(text, add_special_tokens=False).ids
    assert ids and tok.decode(ids, skip_special_tokens=False) == text
    previous = ""
    for offset in range(0, len(ids), width):
        end = min(offset+width,len(ids))
        current = tok.decode(ids[:end],skip_special_tokens=False)
        # Byte-level tokenizers can leave a partial UTF-8 suffix. Do not send
        # replacement characters caused only by an incomplete token sequence.
        if end != len(ids):
            current = current.rstrip("\ufffd")
        assert current.startswith(previous), (previous,current)
        yield current[len(previous):], ids[offset:end], end == len(ids)
        previous = current


def build_app(env, tok):
    parser_classes = {}
    for variant in ("base","candidate","repaired"):
        ns = dict(env)
        parser = next(n for n in source.source(f"4-{variant}-xlam_tool_parser.py").body
                      if isinstance(n, ast.ClassDef) and n.name=="xLAMToolParser")
        run_nodes(ns,[parser])
        parser_classes[variant] = type("XLAMDelegating", (env["DelegatingParser"],),
                                       {"tool_parser_cls": ns["xLAMToolParser"]})
    structural = structural_parser_class(parser_classes["repaired"].tool_parser_cls,
        env["DeltaMessage"],env["DeltaToolCall"],env["DeltaFunctionCall"],env["make_tool_call_id"],
        env["ExtractedToolCallInformation"],env["ToolCall"],env["FunctionCall"])
    parser_classes["structural"] = type("StructuralDelegating",(env["DelegatingParser"],),
                                       {"tool_parser_cls":structural})
    class Serving:
        enable_auto_tools = True
        parser_cls = parser_classes["repaired"]  # request-specific parser created below
        enable_force_include_usage = False
        enable_prompt_tokens_details = False
        _include_reasoning_tokens_details = False
        enable_per_request_metrics = False
        enable_log_outputs = False
        request_logger = None
        system_fingerprint = None
        chat_completion_stream_generator = env["chat_completion_stream_generator"]
        chat_completion_stream_generator_raw = env["chat_completion_stream_generator_raw"]
        _raise_if_error = env["_raise_if_error"]

        def _make_parser(self, request, tokenizer, kwargs):
            return parser_classes[request.variant](tokenizer)

        def get_chat_request_role(self, request):
            return "assistant"

        def create_error_response(self, err, **kwargs):
            logger.error("serving error: %s",err)
            return env["ErrorResponse"](error=env["ErrorInfo"](message=str(err),
                type="InternalServerError",code=kwargs.get("status_code",500)))

        def create_streaming_error_response(self, err):
            return self.create_error_response(err).model_dump_json()

        async def create_chat_completion(self, request, raw_request):
            async def output():
                for text, ids, finished in chunks(tok, request.output, request.width):
                    out = env["CompletionOutput"](index=0,text=text,token_ids=ids,
                        cumulative_logprob=None,logprobs=None,
                        finish_reason=request.finish if finished else None)
                    yield env["RequestOutput"](request_id="fixture",prompt="",
                        prompt_token_ids=[],prompt_logprobs=None,outputs=[out],finished=finished)
                    await asyncio.sleep(0)
            return self.chat_completion_stream_generator(request,output(),"fixture","xlam-fixture",
                [],tok,env["RequestResponseMetadata"](request_id="fixture"))

    app = FastAPI()
    app.state.openai_serving_chat = Serving()
    # FastAPI resolves postponed annotations from function globals.
    app.post("/v1/chat/completions")(env["create_chat_completion"])
    return app


async def read_sse(client, **request):
    events=[]
    async with client.stream("POST","/v1/chat/completions",json=request) as response:
        assert response.status_code==200, response.status_code
        assert response.headers["content-type"].startswith("text/event-stream")
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                events.append(line[6:])
    assert events and events[-1]=="[DONE]" and events.count("[DONE]")==1, events
    return [json.loads(e) for e in events[:-1]]


def reconstruct(events, env):
    names, args, ids, terminals, content = {}, {}, set(), [], []
    for event in events:
        assert "error" not in event, event
        response = env["ChatCompletionStreamResponse"].model_validate(event)
        for choice in response.choices:
            if choice.finish_reason is not None:
                terminals.append(choice.finish_reason)
            if choice.delta.content:
                content.append(choice.delta.content)
            for tc in choice.delta.tool_calls:
                if tc.function.name:
                    assert tc.index not in names and tc.id and tc.id not in ids
                    names[tc.index] = tc.function.name
                    ids.add(tc.id)
                if tc.function.arguments:
                    args[tc.index] = args.get(tc.index,"")+tc.function.arguments
    return names,args,terminals,"".join(content)


class HTTPContract(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = build_env()
        cls.tok = model_tokenizer()
        cls.app = build_app(cls.env,cls.tok)

    async def asyncSetUp(self):
        # Actual TCP loopback and HTTP streaming, not an ASGI-only mock.
        self.sock=socket.socket()
        self.sock.bind(("127.0.0.1",0))
        port=self.sock.getsockname()[1]
        self.server=uvicorn.Server(uvicorn.Config(self.app,log_level="error",lifespan="off",
                                                   access_log=False))
        self.task=asyncio.create_task(self.server.serve(sockets=[self.sock]))
        try:
            async with asyncio.timeout(10):
                while not self.server.started:
                    if self.task.done():
                        self.task.result()
                        raise RuntimeError("HTTP fixture exited during startup")
                    await asyncio.sleep(.01)
            self.client=httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}",timeout=10,trust_env=False)
        except BaseException:
            self.server.should_exit=True
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
            self.sock.close()
            raise

    async def asyncTearDown(self):
        await self.client.aclose()
        self.server.should_exit=True
        try:
            await asyncio.wait_for(self.task,10)
        finally:
            self.sock.close()

    async def test_real_sse_repaired_mixed_calls(self):
        cases=[
            '[{"name":"f","arguments":{"a":1.5}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]',
            '[{"name":"f","arguments":{}},{"name":"g","arguments":{}},{"name":"h","arguments":{"b":2}}]',
        ]
        for text in cases:
            expected=json.loads(text)
            for width in (1,2,7,8192):
                with self.subTest(text=text,width=width):
                    events=await read_sse(self.client,output=text,width=width)
                    names,args,terminal,content=reconstruct(events,self.env)
                    self.assertEqual(names,{i:c["name"] for i,c in enumerate(expected)})
                    self.assertEqual({i:json.loads(v) for i,v in args.items()},
                                     {i:c["arguments"] for i,c in enumerate(expected)})
                    self.assertEqual(terminal,["tool_calls"])
                    self.assertEqual(content,"")

    async def test_original_candidate_duplicate_negative_control(self):
        text='[{"name":"f","arguments":{"a":1}}]'
        events=await read_sse(self.client,output=text,width=8192,variant="candidate")
        names,args,terminal,_=reconstruct(events,self.env)
        self.assertEqual(names,{0:"f"})
        self.assertEqual(terminal,["tool_calls"])
        with self.assertRaises(json.JSONDecodeError):
            json.loads(args[0])

    async def test_structural_nested_name_and_reordered_arguments(self):
        text='[{"name":"f","arguments":{"nested":{"name":"inner","value":2}}},{"name":"g","arguments":{}}]'
        events=await read_sse(self.client,output=text,width=8192,variant="repaired")
        names,_,_,_=reconstruct(events,self.env)
        self.assertIn("inner",names.values())  # preserved actual regression
        cases=[
            text,
            '[{"name":"f","arguments":{"outer":{"inner":{"x":1}}}},{"name":"g","arguments":{}}]',
            '[{"arguments":{"x":1},"name":"f"},{"name":"g","arguments":{}}]',
            json.dumps([{"name":"f","arguments":{"message":"café 東京 } brace \"quoted\""}},
                        {"name":"g","arguments":{}}],ensure_ascii=False),
        ]
        for text in cases:
            expected=json.loads(text)
            for width in (1,2,7,8192):
                with self.subTest(text=text,width=width):
                    events=await read_sse(self.client,output=text,width=width,variant="structural")
                    names,args,terminal,content=reconstruct(events,self.env)
                    self.assertEqual(names,{i:c["name"] for i,c in enumerate(expected)})
                    self.assertEqual({i:json.loads(v) for i,v in args.items()},
                                     {i:c["arguments"] for i,c in enumerate(expected)})
                    self.assertEqual((terminal,content),(["tool_calls"],""))

    async def test_structural_wrapped_and_plain_text(self):
        body='[{"arguments":{"nested":{"name":"inner","value":"café"}},"name":"f"},{"name":"g","arguments":{}}]'
        expected=json.loads(body)
        for prefix,suffix,content in (
                ("[TOOL_CALLS] ","",""), ("<tool_call>","</tool_call>",""),
                ("```json\n","\n```",""), ("```\n","\n```",""),
                ("<think>checking</think> ","","<think>checking</think>")):
            for width in (1,2,7,8192):
                with self.subTest(prefix=prefix,width=width):
                    events=await read_sse(self.client,output=prefix+body+suffix,width=width,variant="structural")
                    names,args,terminal,plain=reconstruct(events,self.env)
                    self.assertEqual(names,{i:c["name"] for i,c in enumerate(expected)})
                    self.assertEqual({i:json.loads(v) for i,v in args.items()},
                                     {i:c["arguments"] for i,c in enumerate(expected)})
                    self.assertEqual((terminal,plain),(["tool_calls"],content))
        for plain in ("[ordinary]", "  prose <tool_call>"+body+"</tool_call>", "    "):
            events=await read_sse(self.client,output=plain,width=1,variant="structural")
            self.assertEqual(reconstruct(events,self.env),({}, {}, ["stop"], plain))

    async def test_structural_wrapper_end_gate(self):
        body='[{"name":"f","arguments":{}}]'
        for text in ("<tool_call>"+body,"```json\n"+body+"\n`","<tool_call>"+body+"</tool_calX>"):
            events=await read_sse(self.client,output=text,width=2,variant="structural")
            self.assertTrue(any("error" in event for event in events),text)
            self.assertFalse(any(c.get("finish_reason") in {"stop","tool_calls"}
                                 for e in events for c in e.get("choices",[])),text)
        events=await read_sse(self.client,output="<tool_call>"+body,width=2,variant="structural",finish="length")
        names,args,terminal,_=reconstruct(events,self.env)
        self.assertEqual((names,{i:json.loads(v) for i,v in args.items()},terminal),
                         ({0:"f"},{0:{}},["length"]))

    async def test_structural_malformed_reports_error(self):
        for text in ('[{"name":"f","name":"g","arguments":{}}]',
                     '[{"name":"f","arguments":{"x":NaN}}]'):
            with self.subTest(text=text):
                events=await read_sse(self.client,output=text,width=8192,variant="structural")
                self.assertTrue(any("error" in event for event in events))
                self.assertFalse(any(c.get("finish_reason") in {"stop","tool_calls"}
                                 for e in events for c in e.get("choices",[])))

    async def test_structural_incomplete_stop_and_length(self):
        text='[{"name":"f","arguments":{}},{"name":"g","arguments":'
        events=await read_sse(self.client,output=text,width=2,variant="structural",finish="stop")
        self.assertTrue(any("error" in event for event in events))
        self.assertFalse(any(c.get("finish_reason") in {"stop","tool_calls"}
                             for e in events for c in e.get("choices",[])))
        events=await read_sse(self.client,output=text,width=2,variant="structural",finish="length")
        names,args,terminal,_=reconstruct(events,self.env)
        self.assertEqual((names,{i:json.loads(v) for i,v in args.items()},terminal),
                         ({0:"f"},{0:{}},["length"]))

    async def test_parallel_false_and_none_policy(self):
        text='[{"name":"f","arguments":{}},{"name":"g","arguments":{"b":2}}]'
        events=await read_sse(self.client,output=text,width=8192,parallel_tool_calls=False)
        names,args,terminal,_=reconstruct(events,self.env)
        self.assertEqual((names,{i:json.loads(v) for i,v in args.items()},terminal),
                         ({0:"f"},{0:{}},["tool_calls"]))
        events=await read_sse(self.client,output=text,width=2,tool_choice="none")
        names,args,terminal,content=reconstruct(events,self.env)
        self.assertEqual((names,args,terminal,content),({}, {}, ["stop"], text))

    async def test_length_and_error_terminal_are_not_success(self):
        text='[{"name":"f","arguments":{"a":1}}]'
        events=await read_sse(self.client,output=text,width=2,finish="length")
        _,_,terminal,_=reconstruct(events,self.env)
        self.assertEqual(terminal,["length"])
        events=await read_sse(self.client,output=text,width=2,finish="error")
        self.assertTrue(any("error" in event for event in events))
        self.assertFalse(any(c.get("finish_reason") in {"stop","tool_calls"}
                         for e in events for c in e.get("choices",[])))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source-dir",type=Path)
    cli.add_argument("--ascii-smoke",action="store_true",help="explicit local smoke only; not model-tokenizer evidence")
    args,remaining=cli.parse_known_args()
    SOURCE_DIR=args.source_dir
    source.SOURCE_DIR=SOURCE_DIR
    ASCII_SMOKE=args.ascii_smoke
    unittest.main(argv=[__file__,*remaining])
