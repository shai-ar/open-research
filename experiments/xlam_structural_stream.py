"""Bounded structural streaming for anchored xLAM JSON-array frames.

Emit each complete, delimiter-confirmed object once; validate wrapper endings
and never promote embedded markup in ordinary text to executable tool calls.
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
    def __init__(self, max_chars=65536, max_calls=128, suffix=""):
        if type(max_chars) is not int or type(max_calls) is not int or min(max_chars,max_calls)<1:
            raise ValueError("positive integer limits required")
        self.max_chars=max_chars
        self.max_calls=max_calls
        self.end=0
        self.previous=""
        self.started=False
        self.closed=False
        self.array_closed=False
        self.suffix=suffix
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
            if self.array_closed:
                tail=current[pos:]
                if self.suffix and len(tail)<len(self.suffix) and self.suffix.startswith(tail):
                    return out
                if not tail.startswith(self.suffix) or tail[len(self.suffix):].strip():
                    raise StructuralStreamError("invalid or trailing wrapper content")
                self.closed=True
                return out
            if pos==len(current):
                return out
            if current[pos]=="]":
                # A nonempty array closes only after a delimiter-confirmed
                # object. This rejects a trailing comma (including split).
                if self.count:
                    raise StructuralStreamError("trailing comma in tool array")
                self.end=pos+1
                self.array_closed=True
                continue
            if current[pos]!="{":
                raise StructuralStreamError("expected tool object")
            try:
                call, end=self.decoder.raw_decode(current,pos)
            except json.JSONDecodeError:
                return out  # incomplete current object; no partial name/args
            except RecursionError as exc:
                raise StructuralStreamError("tool object nesting limit exceeded") from exc
            end=_whitespace(current,end)
            if end==len(current):
                return out  # wait for the following comma or closing bracket
            delimiter=current[end]
            if delimiter not in ",]":
                raise StructuralStreamError("invalid tool array delimiter")
            if (not isinstance(call,dict) or set(call)!={"name","arguments"}
                    or not isinstance(call["name"],str) or not call["name"].strip()
                    or not isinstance(call["arguments"],dict)):
                raise StructuralStreamError("unsupported tool object shape")
            # json.dumps with allow_nan=False also rejects exponent overflow.
            try:
                encoded=json.dumps(call["arguments"],ensure_ascii=False,allow_nan=False)
            except (ValueError, RecursionError) as exc:
                raise StructuralStreamError("nonfinite argument value") from exc
            if self.count>=self.max_calls:
                raise StructuralStreamError("tool count limit exceeded")
            out.append((self.count,call,encoded))
            self.count+=1
            self.end=end+1
            self.array_closed=delimiter=="]"


class FramedArrayStream:
    """Incrementally distinguish anchored JSON frames and plain content.

    Bare arrays and [TOOL_CALLS] are suffixless. XML and fenced JSON require
    their closing markers. A leading explicit think block is preserved as
    ordinary content (native reasoning parsers may remove it before us).
    Once plain content is chosen, later markup is never interpreted as tools.
    """
    MARKERS = (("[TOOL_CALLS]", ""), ("<tool_call>", "</tool_call>"),
               ("```json", "```"), ("```\n", "```"))
 
    def __init__(self,max_chars=65536,max_calls=128):
        self.max_chars=max_chars
        self.max_calls=max_calls
        self.previous=""
        self.mode=None
        self.payload_start=0
        self.content_end=0
        self.array=None
        self.pending=False
        self.closed=False

    def advance(self,current):
        # Plain text is not subject to the tool-array size limit once classified.
        if not current.startswith(self.previous):
            raise StructuralStreamError("stream rewritten")
        self.previous=current
        if self.mode=="plain":
            content=current[self.content_end:]
            self.content_end=len(current)
            return content,[]
        if len(current)>self.max_chars:
            raise StructuralStreamError("tool framing character limit exceeded")
        content=""
        if self.mode is None:
            start=_whitespace(current,self.content_end)
            rest=current[start:]
            if not rest:
                return "",[]
            # Explicit reasoning prefix only; don't treat arbitrary prose
            # followed by markup as a tool frame.
            if "<think>".startswith(rest) and rest!="<think>":
                self.pending=True
                return "",[]
            if rest.startswith("<think>"):
                stop=current.find("</think>",start+len("<think>"))
                if stop<0:
                    self.pending=True
                    return "",[]
                end=stop+len("</think>")
                content=current[self.content_end:end]
                self.content_end=end
                start=_whitespace(current,end)
                rest=current[start:]
                if not rest:
                    self.pending=False
                    return content,[]
            elif "</think>".startswith(rest) and rest!="</think>":
                self.pending=True
                return "",[]
            elif rest.startswith("</think>"):
                end=start+len("</think>")
                content=current[self.content_end:end]
                self.content_end=end
                start=_whitespace(current,end)
                rest=current[start:]
                if not rest:
                    self.pending=False
                    return content,[]
            marker=next(((m,s) for m,s in self.MARKERS if rest.startswith(m)),None)
            if marker is not None:
                prefix,suffix=marker
                payload_start=start+len(prefix)
                body_at=_whitespace(current,payload_start)
                if body_at==len(current):
                    self.pending=True
                    return content,[]
                if current[body_at]!="[":
                    # An ordinary fenced code block is plain, but an explicit
                    # tool wrapper must not silently downgrade malformed data.
                    if prefix.startswith("```"):
                        self.mode="plain"
                    else:
                        raise StructuralStreamError("tool wrapper requires an array")
                else:
                    self.mode="array"
                    self.payload_start=payload_start
                    self.array=BareArrayStream(self.max_chars,self.max_calls,suffix)
            elif any(m.startswith(rest) for m,_ in self.MARKERS):
                self.pending=True
                return content,[]
            elif rest.startswith("["):
                after=_whitespace(current,start+1)
                if after==len(current):
                    self.pending=True
                    return content,[]
                if current[after] in "{]":
                    self.mode="array"
                    self.payload_start=start
                    self.array=BareArrayStream(self.max_chars,self.max_calls)
                else:
                    self.mode="plain"
            else:
                self.mode="plain"
            self.pending=False
            if self.mode=="plain":
                content+=current[self.content_end:]
                self.content_end=len(current)
                return content,[]
        records=self.array.advance(current[self.payload_start:])
        self.closed=self.array.closed
        return content,records

    def incomplete(self):
        return self.pending or (self.mode=="array" and not self.closed)

    def finish_content(self):
        if self.mode is None and not self.pending:
            content=self.previous[self.content_end:]
            self.content_end=len(self.previous)
            return content
        return ""


def structural_parser_class(base, DeltaMessage, DeltaToolCall, DeltaFunctionCall, make_id,
                            ExtractedToolCallInformation=None, ToolCall=None, FunctionCall=None):
    """Use native DTOs and shared finalizer ledger with structural framing."""
    class StructuralXLAM(base):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self._framed_stream=FramedArrayStream()
            # Native finalizer owns this list. Keep any inherited legacy alias
            # synchronized, including the original upstream base.
            self.streamed_args=self.streamed_args_for_tool

        def extract_tool_calls_streaming(self,previous_text,current_text,delta_text,
                                        previous_token_ids,current_token_ids,delta_token_ids,request):
            content,records=self._framed_stream.advance(current_text)
            if not records and not content:
                return None
            deltas=[]
            for index,call,args in records:
                self.prev_tool_call_arr.append(call)
                self.streamed_args_for_tool.append(args)
                self.current_tool_id=index
                self.current_tool_name_sent=True
                if hasattr(self,"current_tools_sent"):
                    self.current_tools_sent.append(True)
                deltas.append(DeltaToolCall(index=index,type="function",id=make_id(),
                    function=DeltaFunctionCall(name=call["name"],arguments=args).model_dump(exclude_none=True)))
            return DeltaMessage(content=content or None,tool_calls=deltas)

        def extract_tool_calls(self,model_output,request):
            if ExtractedToolCallInformation is None:
                raise RuntimeError("native full-response DTOs are required")
            framed=FramedArrayStream()
            content,records=framed.advance(model_output)
            if framed.incomplete():
                raise StructuralStreamError("generation stopped before complete tool frame")
            content+=framed.finish_content()
            calls=[ToolCall(type="function",id=make_id(),
                            function=FunctionCall(name=call["name"],arguments=args))
                   for _,call,args in records]
            return ExtractedToolCallInformation(tools_called=bool(calls),tool_calls=calls,
                                                content=content or None)

        def finish_structural_content(self):
            content=self._framed_stream.finish_content()
            return DeltaMessage(content=content) if content else None
    return StructuralXLAM


def structural_processor_class(native):
    """Preserve native finish reasons but reject incomplete tool frames on stop.

    This wrapper sits at the processor boundary where engine stop versus
    length is known; the parser method alone has no finish reason.
    """
    class StructuralProcessor(native):
        def step(self, delta_text, delta_token_ids, finish_reason, prompt_token_ids):
            result=super().step(delta_text,delta_token_ids,finish_reason,prompt_token_ids)
            tool=getattr(self.parser,"_tool_parser",None)
            if getattr(tool,"_framed_stream",None) is not None:
                if finish_reason=="stop" and tool._framed_stream.incomplete():
                    raise StructuralStreamError("generation stopped before complete tool frame")
                if finish_reason in {"stop","length"}:
                    tail=tool.finish_structural_content()
                    if tail:
                        if result.delta is None:
                            result=result._replace(delta=tail)
                        else:
                            result.delta.content=(result.delta.content or "")+(tail.content or "")
            return result
    return StructuralProcessor
