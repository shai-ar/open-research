import json
import unittest

from xlam_complete_array import CompleteToolArray, ToolArrayError


class CompletedArrayTests(unittest.TestCase):
    def parse(self, chunks, **limits):
        buf = CompleteToolArray(**limits)
        for chunk in chunks:
            self.assertIsNone(buf.feed(chunk))
        return [(name, json.loads(args)) for name, args in buf.finish()]

    def test_all_two_way_splits_and_chunk_widths(self):
        text = '[{"name":"f","arguments":{"nested":{"x":"}","u":"é"},"a":[1,2]}},{"name":"g","arguments":{}}]'
        expected = [("f", {"nested": {"x": "}", "u": "é"}, "a": [1, 2]}), ("g", {})]
        for i in range(len(text)+1):
            with self.subTest(split=i):
                self.assertEqual(self.parse([text[:i], text[i:]]), expected)
        for width in range(1, len(text)+1):
            self.assertEqual(self.parse([text[i:i+width] for i in range(0,len(text),width)]), expected)

    def test_supported_wrappers(self):
        text = '[{"name":"f","arguments":{"x":1}}]'
        for framed in (text, "<tool_call>"+text+"</tool_call>", "```json\n"+text+"\n```"):
            self.assertEqual(self.parse(list(framed)), [("f", {"x": 1})])

    def test_malformed_and_ambiguous_never_release(self):
        for text in ('[{"name":"f","arguments":{}}', '[{"name":"f","arguments":{}},]',
                     '[{"name":"f","name":"g","arguments":{}}]',
                     '[{"name":"f","arguments":{"x":1,"x":2}}]',
                     '[{"name":"f","arguments":{"x":NaN}}]',
                     '[{"name":"f","arguments":{"x":1e999}}]',
                     '[{"name":"f","arguments":[]}]','[]',
                     '[{"name":"f","arguments":{}}] trailing'):
            with self.subTest(text=text):
                with self.assertRaises(ToolArrayError):
                    self.parse(list(text))

    def test_limits_and_terminal_state(self):
        stream = CompleteToolArray(max_chars=4)
        stream.feed("1234")
        with self.assertRaisesRegex(ToolArrayError, "limit"):
            stream.feed("5")
        with self.assertRaisesRegex(ToolArrayError, "closed"):
            stream.finish()
        with self.assertRaises(ToolArrayError):
            self.parse(['[{"name":"f","arguments":{}},{"name":"g","arguments":{}}]'], max_calls=1)
        stream = CompleteToolArray()
        stream.feed('[{"name":"f","arguments":{}}]')
        self.assertEqual(stream.finish(), [("f", "{}")])
        with self.assertRaisesRegex(ToolArrayError, "closed"):
            stream.finish()


if __name__ == "__main__":
    unittest.main()
