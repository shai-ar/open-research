"""Bounded, opt-in fail-closed completed-output fallback for xLAM JSON arrays.

No tool call is released before complete output validation. This trades
incremental latency for correctness and does not change native vLLM streaming.
"""
import json


class ToolArrayError(ValueError):
    """The completed output does not satisfy the supported tool-call contract."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ToolArrayError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ToolArrayError(f"non-finite JSON constant: {value}")


class CompleteToolArray:
    def __init__(self, max_chars=65536, max_calls=128):
        if type(max_chars) is not int or type(max_calls) is not int or min(max_chars, max_calls) < 1:
            raise ValueError("positive integer limits required")
        self.max_chars = max_chars
        self.max_calls = max_calls
        self._closed = False
        self._size = 0
        self._chunks = []

    def feed(self, chunk):
        if self._closed:
            raise ToolArrayError("stream already closed")
        if not isinstance(chunk, str) or self._size + len(chunk) > self.max_chars:
            self._closed = True
            self._chunks.clear()
            raise ToolArrayError("invalid chunk or output limit exceeded")
        if chunk:
            self._chunks.append(chunk)
            self._size += len(chunk)

    def finish(self):
        if self._closed:
            raise ToolArrayError("stream already closed")
        self._closed = True
        text = "".join(self._chunks).strip()
        self._chunks.clear()
        if text.startswith("<tool_call>") and text.endswith("</tool_call>"):
            text = text[len("<tool_call>"):-len("</tool_call>")].strip()
        elif text.startswith("```json\n") and text.endswith("\n```"):
            text = text[len("```json\n"):-len("\n```")].strip()
        try:
            calls = json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ToolArrayError("invalid completed tool array") from exc
        if not isinstance(calls, list) or not calls or len(calls) > self.max_calls:
            raise ToolArrayError("expected a nonempty bounded tool array")
        result = []
        for call in calls:
            if (not isinstance(call, dict) or set(call) != {"name", "arguments"}
                    or not isinstance(call["name"], str) or not call["name"].strip()
                    or not isinstance(call["arguments"], dict)):
                raise ToolArrayError("invalid tool call structure")
            # allow_nan=False also catches JSON numeric exponent overflow, e.g. 1e999.
            try:
                arguments = json.dumps(call["arguments"], ensure_ascii=True, allow_nan=False,
                                       separators=(",", ":"))
            except (ValueError, RecursionError) as exc:
                raise ToolArrayError("invalid tool arguments") from exc
            result.append((call["name"], arguments))
        return result
