"""Opt-in native xLAM research plugin, pinned to the tested upstream ABI.

Import only in a dedicated vLLM API server process. Never changes the built-in
xlam registry entry or files on disk. The chat processor guard is installed
in-process because finish_reason is not available in a ToolParser callback.
"""
from importlib.metadata import distribution
import hashlib
import os

BASE_REV = "61fffbc9c81d802c8c0b61cc647f5291e6f59f5f"
PARSER_NAME = "xlam_structural_research"
PINS = {
    "vllm/tool_parsers/xlam_tool_parser.py": "d2184dc6be87c5d75cfc3996cb7659d0b3a1d850",
    "vllm/tool_parsers/abstract_tool_parser.py": "642673507b750cf7b319587fd1ef58b440e7dbce",
    "vllm/parser/abstract_parser.py": "754362db68fb03b5a6926ae278e154097670d612",
    "vllm/parser/parser_manager.py": "1038bd08da244a89c803974a7af93d5114441cf2",
    "vllm/entrypoints/openai/chat_completion/stream_processor.py": "4e90b273609fbe5d97adeb5dc28e6a19322792cf",
    "vllm/entrypoints/openai/chat_completion/serving.py": "ffe218e37b41a4bc9013c2fa081ae761fb3a57e9",
    "vllm/entrypoints/openai/chat_completion/api_router.py": "ce9decd694bb4542df5005d9f44f7e0ad608a627",
    "vllm/entrypoints/openai/chat_completion/protocol.py": "153a391ddfd6010603bb4739ee7b0abe8439e662",
}
RELEASE_PINS={**PINS,
    "vllm/tool_parsers/xlam_tool_parser.py":"dec34fc0b9a1f77648cdbab701d9ea745a24b0ba",
    "vllm/entrypoints/openai/chat_completion/serving.py":"ddf60d4c85365882e454703f157c710e7727491c",
    "vllm/entrypoints/openai/chat_completion/api_router.py":"0997e8d6347ee34f42dcba65e9bb1395f776a317",
    "vllm/entrypoints/openai/chat_completion/protocol.py":"fcd02016525acb59496b603276cb40261782383e",
}
def verify_installation():
    dist=distribution("vllm")
    profile=os.environ.get("XLAM_NATIVE_PROFILE","exact")
    if profile=="exact":
        pins=PINS; revision=BASE_REV
    elif profile=="release-0.35.0":
        if dist.version not in {"0.35.0","0.35.0+cpu"}:
            raise RuntimeError(f"release profile requires v0.35.0 CPU: {dist.version}")
        pins=RELEASE_PINS; revision="v0.35.0 (separate release compatibility)"
    else:
        raise RuntimeError(f"unknown native profile: {profile}")
    for path,expected in pins.items():
        raw=dist.locate_file(path).read_bytes()
        actual=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
        if actual!=expected:
            raise RuntimeError(f"installed vLLM source mismatch: {path} {actual} != {expected}")
    print(f"Native vLLM {dist.version}: all {len(pins)} source pins match {revision}",flush=True)

verify_installation()

from vllm.entrypoints.generate.base.protocol import (
    DeltaMessage, DeltaToolCall, DeltaFunctionCall, ExtractedToolCallInformation,
    ToolCall, FunctionCall,
)
from vllm.tool_parsers.abstract_tool_parser import ToolParserManager
from vllm.tool_parsers.xlam_tool_parser import xLAMToolParser
from vllm.renderers.chat_utils import make_tool_call_id
from vllm.entrypoints.openai.chat_completion import serving
from xlam_structural_stream import structural_parser_class, structural_processor_class

StructuralXLAM = structural_parser_class(
    xLAMToolParser, DeltaMessage, DeltaToolCall, DeltaFunctionCall, make_tool_call_id,
    ExtractedToolCallInformation, ToolCall, FunctionCall,
)
ToolParserManager.register_module(PARSER_NAME, module=StructuralXLAM, force=False)
# Scope: OpenAIServingChat API; do not claim derender or other endpoints.
serving.ChatStreamProcessor = structural_processor_class(serving.ChatStreamProcessor)
print(f"Registered {PARSER_NAME} and installed chat terminal guard",flush=True)
