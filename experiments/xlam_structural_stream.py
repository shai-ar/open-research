"""Opt-in structural streaming for bare xLAM JSON arrays.

Emit each complete, delimiter-confirmed tool object once. Unlike the closed
candidate's regex, never count a nested argument key as another tool. This
research overlay handles bare JSON arrays only, delegates wrappers/plain text,
and trades partial argument-token streaming for a complete-object boundary.
"""
from __future__ import annotations

import json


class StructuralStreamError(ValueError):
    pass


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise StructuralStreamError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _reject_constant(value):
    raise StructuralStreamError(f"nonfinite JSON constant: {value}")


def _whitespace(text, offset):
    while offset < len(text) and text[offset] in " \t\r\n":
        offset += 1
    return offset


class BareArrayStream:
    """Parse complete objects using a monotonic cursor over cumulative text.

    The incomplete current object may be retried on later chunks; bounds cap
    accepted input, and prior completed objects are not scanned again.
    """
    def __init__(self, max_chars=65536, max_calls=128):
        if type(max_chars) is not int or type(max_calls) is not int or min(max_chars,max_calls)<1:
            raise ValueError("positive integer limits required")
        self.max_chars=max_chars
        self.max_calls=max_calls
        self.end=0
        self.previous=""
        self.started=False
        self.closed=False
        self.count=0
        self.decoder=json.JSONDecoder(object_pairs_hook=_unique_pairs,parse_constant=_reject_constant)

    def advance(self, current):
        if len(current)>self.max_chars or not current.startswith(self.previous):
            raise StructuralStreamError("stream rewritten or character limit exceeded")
        self.previous=current
        if not self.started:
            pos=_whitespace(current,0)
            if pos==len(current):
                return []
            if current[pos]!="[":
                raise StructuralStreamError("bare JSON array required")
            self.end=pos+1
            self.started=True
        out=[]
        while True:
            pos=_whitespace(current,self.end)
            if self.closed:
                if pos != len(current):
                    raise StructuralStreamError("trailing content after tool array")
                return out
            if pos==len(current):
                return out
            if current[pos]=="]":
                # A nonempty array closes only after a delimiter-confirmed
                # object. This rejects a trailing comma (including split).
                if self.count:
                    raise StructuralStreamError("trailing comma in tool array")
                self.end=pos+1
                self.closed=True
                continue
            if current[pos]!="{":
                raise StructuralStreamError("expected tool object")
            try:
                call, end=self.decoder.raw_decode(current,pos)
            except json.JSONDecodeError:
                return out  # incomplete current object; no partial name/args
            end=_whitespace(current,end)
            if end==len(current):
                return out  # wait for the following comma or closing bracket
            delimiter=current[end]
            if delimiter not in ",]":
                raise StructuralStreamError("invalid tool array delimiter")
            if (not isinstance(call,dict) or set(call)!={"name","arguments"}
                    or not isinstance(call["name"],str) or not call["name"]
                    or not isinstance(call["arguments"],dict)):
                raise StructuralStreamError("unsupported tool object shape")
            # json.dumps with allow_nan=False also rejects exponent overflow.
            try:
                encoded=json.dumps(call["arguments"],ensure_ascii=False,allow_nan=False)
            except ValueError as exc:
                raise StructuralStreamError("nonfinite argument value") from exc
            if self.count>=self.max_calls:
                raise StructuralStreamError("tool count limit exceeded")
            out.append((self.count,call,encoded))
            self.count+=1
            self.end=end+1
            self.closed=delimiter=="]"


def structural_parser_class(base, DeltaMessage, DeltaToolCall, DeltaFunctionCall, make_id):
    """Wrap the repaired source parser while keeping native DTO/state contracts."""
    class StructuralXLAM(base):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self._bare_stream=BareArrayStream()
            self._bare_mode=None
            self._bare_pending=False

        def extract_tool_calls_streaming(self,previous_text,current_text,delta_text,
                                        previous_token_ids,current_token_ids,delta_token_ids,request):
            if self._bare_mode is None:
                trimmed=current_text.lstrip()
                if not trimmed or trimmed=="[":
                    self._bare_pending=trimmed=="["
                    return None  # await enough prefix to distinguish a wrapper
                after=trimmed[1:].lstrip() if trimmed.startswith("[") else None
                if after is not None and not after:
                    self._bare_pending=True
                    return None
                self._bare_mode=after is not None and after.startswith(("{","]"))
                self._bare_pending=False
            if not self._bare_mode:
                # The standard repaired path handles wrappers and plain text.
                # If whitespace/prefix was buffered above, restore it once.
                if not self._bare_stream.started and previous_text.strip() in {"","["}:
                    delta_text=current_text
                return super().extract_tool_calls_streaming(previous_text,current_text,delta_text,
                    previous_token_ids,current_token_ids,delta_token_ids,request)
            records=self._bare_stream.advance(current_text)
            if not records:
                return None
            deltas=[]
            for index,call,args in records:
                self.prev_tool_call_arr.append(call)
                self.streamed_args.append(args)
                self.current_tool_id=index
                self.current_tool_name_sent=True
                self.current_tools_sent.append(True)
                deltas.append(DeltaToolCall(index=index,type="function",id=make_id(),
                    function=DeltaFunctionCall(name=call["name"],arguments=args).model_dump(exclude_none=True)))
            return DeltaMessage(tool_calls=deltas)
    return StructuralXLAM


def structural_processor_class(native):
    """Preserve native finish reasons but reject incomplete bare arrays on stop.

    This wrapper sits at the processor boundary where engine stop versus
    length is known; the parser method alone has no finish reason.
    """
    class StructuralProcessor(native):
        def step(self, delta_text, delta_token_ids, finish_reason, prompt_token_ids):
            result=super().step(delta_text,delta_token_ids,finish_reason,prompt_token_ids)
            tool=getattr(self.parser,"_tool_parser",None)
            if finish_reason=="stop" and (
                    getattr(tool,"_bare_pending",False) or
                    (getattr(tool,"_bare_mode",False) and not tool._bare_stream.closed)):
                raise StructuralStreamError("generation stopped before complete tool array")
            return result
    return StructuralProcessor
