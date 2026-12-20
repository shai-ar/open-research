import json
import unittest
from xlam_structural_stream import BareArrayStream, StructuralStreamError


class StructuralTests(unittest.TestCase):
    def collect(self,text,width):
        stream=BareArrayStream()
        calls=[]
        for end in range(width,len(text)+width,width):
            calls.extend(stream.advance(text[:min(end,len(text))]))
        self.assertTrue(stream.closed)
        return [(index,call["name"],json.loads(args)) for index,call,args in calls]

    def test_nested_keys_braces_escapes_and_reordered_fields(self):
        cases=[
            '[{"name":"f","arguments":{"nested":{"name":"inner","value":2}}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{"value":"} brace \\"quoted\\""}},{"name":"g","arguments":{}}]',
            '[{"name":"f","arguments":{"outer":{"inner":{"x":1}}}},{"name":"g","arguments":{}}]',
            '[{"arguments":{"x":1},"name":"f"},{"name":"g","arguments":{}}]',
        ]
        for text in cases:
            expected=[(i,c["name"],c["arguments"]) for i,c in enumerate(json.loads(text))]
            for width in range(1,len(text)+1):
                with self.subTest(text=text,width=width):
                    self.assertEqual(self.collect(text,width),expected)

    def test_emits_first_only_after_delimiter_before_second_complete(self):
        stream=BareArrayStream()
        prefix='[{"name":"f","arguments":{}}'
        self.assertEqual(stream.advance(prefix),[])
        calls=stream.advance(prefix+',')
        self.assertEqual([(i,c["name"],a) for i,c,a in calls],[(0,"f","{}")])
        self.assertEqual(stream.advance(prefix+',{"name":"g"'),[])
        self.assertEqual(len(stream.advance(prefix+',{"name":"g","arguments":{}}]')),1)
        self.assertTrue(stream.closed)

    def test_ambiguous_malformed_or_limit_rejected(self):
        for text in ('[{"name":"f","name":"g","arguments":{}}]',
                     '[{"name":"f","arguments":{"x":NaN}}]',
                     '[{"name":"f","arguments":{"x":1e999}}]',
                     '[{"name":"f","arguments":{}} trailing]',
                     '[{"name":"f","arguments":{}},]',
                     '[{"name":"f","arguments":{}}] trailing',
                     '[{"name":"f","arguments":[]}]'):
            with self.subTest(text=text):
                with self.assertRaises(StructuralStreamError):
                    BareArrayStream().advance(text)
        stream=BareArrayStream(max_chars=3)
        with self.assertRaises(StructuralStreamError):
            stream.advance("[123")
        stream=BareArrayStream(max_calls=1)
        with self.assertRaises(StructuralStreamError):
            stream.advance('[{"name":"f","arguments":{}},{"name":"g","arguments":{}}]')

    def test_rewrites_rejected_and_empty_array(self):
        stream=BareArrayStream()
        stream.advance("[")
        with self.assertRaises(StructuralStreamError):
            stream.advance("x")
        stream=BareArrayStream()
        self.assertEqual(stream.advance(" [ ] "),[])
        self.assertTrue(stream.closed)


if __name__=="__main__":
    unittest.main()
