"""Full installed native vLLM CLI + tiny locally generated Llama model smoke.

The constrained token fixture forces known JSON, not learned xLAM behavior.
No external weights or real tool effects. The independent HTTP lane covers
real Salesforce tokenization and arbitrary chunk boundaries.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import httpx

from vllm_xlam_native_plugin import PARSER_NAME, verify_installation
from xlam_structural_stream import FramedArrayStream, StructuralStreamError

BODY='[{"arguments":{"nested":{"name":"inner","value":2}},"name":"f"},{"name":"g","arguments":{}}]'
OUTPUTS=[BODY, "<tool_call>"+BODY+"</tool_call>", "```json\n"+BODY+"\n```",
         "<tool_call>"+BODY, "plain <tool_call>"+BODY+"</tool_call>"]
API_KEY="local-fixture-key"
TOOLS=[{"type":"function","function":{"name":n,"description":"No-op test fixture",
                                      "parameters":{"type":"object","additionalProperties":True}}}
       for n in ("f","g")]

def create_model(directory):
    import torch
    from tokenizers import Tokenizer,models,pre_tokenizers
    from transformers import LlamaConfig,LlamaForCausalLM,PreTrainedTokenizerFast
    vocab={"<pad>":0,"<bos>":1,"<eos>":2,"<unk>":3,"hello":4}
    vocab.update({value:i for i,value in enumerate(OUTPUTS,5)})
    raw=Tokenizer(models.WordLevel(vocab,unk_token="<unk>"))
    raw.pre_tokenizer=pre_tokenizers.Whitespace()
    tokenizer=PreTrainedTokenizerFast(tokenizer_object=raw,bos_token="<bos>",
        eos_token="<eos>",pad_token="<pad>",unk_token="<unk>")
    tokenizer.chat_template="{{ bos_token }}{% for message in messages %}{{ message['role'] }} {{ message['content'] }} {% endfor %}{% if add_generation_prompt %}assistant {% endif %}"
    tokenizer.save_pretrained(directory)
    torch.manual_seed(7)
    model=LlamaForCausalLM(LlamaConfig(vocab_size=len(vocab),hidden_size=128,
        intermediate_size=256,num_hidden_layers=1,num_attention_heads=2,
        num_key_value_heads=1,max_position_embeddings=256,bos_token_id=1,
        eos_token_id=2,pad_token_id=0,tie_word_embeddings=False))
    model.save_pretrained(directory,safe_serialization=True)
    for i,value in enumerate(OUTPUTS,5):
        assert tokenizer.decode([i],skip_special_tokens=False)==value
    print("Created deterministic tiny Llama weights and controlled-token fixture",flush=True)


def collect(events):
    names,args,ids,terminal,plain={},{},set(),[],[]
    for event in events:
        assert "error" not in event,event
        for choice in event["choices"]:
            if choice["finish_reason"] is not None:
                terminal.append(choice["finish_reason"])
            delta=choice["delta"]
            if delta.get("content"):
                plain.append(delta["content"])
            for call in delta.get("tool_calls",[]):
                idx=call["index"]; fn=call.get("function",{})
                if fn.get("name"):
                    assert idx not in names and call.get("id") and call["id"] not in ids
                    names[idx]=fn["name"];ids.add(call["id"])
                if fn.get("arguments"):
                    args[idx]=args.get(idx,"")+fn["arguments"]
    return names,{i:json.loads(arg) for i,arg in args.items()},terminal,"".join(plain)


class NativeServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verify_installation()
        cls.tmp=tempfile.TemporaryDirectory(prefix="xlam-native-")
        cls.addClassCleanup(cls.tmp.cleanup)
        root=Path(cls.tmp.name)
        model=root/"model"
        create_model(model)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        cls.log=(root/"server.log").open("w+")
        cls.addClassCleanup(cls.log.close)
        env=dict(os.environ,OMP_NUM_THREADS="2",VLLM_CPU_KVCACHE_SPACE="1",
                 VLLM_CPU_OMP_THREADS_BIND="nobind", VLLM_CPU_CI_ENV="1",
                 MAX_JOBS="2", TORCHINDUCTOR_COMPILE_THREADS="1", HF_HUB_OFFLINE="1",
                 TRANSFORMERS_OFFLINE="1",PYTHONUNBUFFERED="1",
                 PYTHONPATH=str(Path(__file__).resolve().parent)+os.pathsep+os.environ.get("PYTHONPATH",""))
        argv=["vllm","serve",str(model),"--host","127.0.0.1","--port",str(port),
              "--served-model-name","xlam-tiny-fixture","--dtype","float32",
              "--max-model-len","128","--max-num-seqs","2","--enforce-eager",
              "--enable-auto-tool-choice","--tool-call-parser",PARSER_NAME,
              "--tool-parser-plugin","vllm_xlam_native_plugin","--api-key",API_KEY]
        cls.proc=subprocess.Popen(argv,stdout=cls.log,stderr=subprocess.STDOUT,env=env,
                                  start_new_session=True)
        cls.addClassCleanup(cls.stop_server)
        cls.client=httpx.Client(base_url=f"http://127.0.0.1:{port}",
                                headers={"Authorization":f"Bearer {API_KEY}"},
                                timeout=httpx.Timeout(180,connect=5),trust_env=False)
        cls.addClassCleanup(cls.client.close)
        deadline=time.monotonic()+240
        while time.monotonic()<deadline:
            if cls.proc.poll() is not None:
                raise RuntimeError(f"native server exited: {cls.proc.returncode}")
            try:
                if cls.client.get("/health",timeout=2).status_code==200:
                    print("Full native CLI reached healthy state",flush=True)
                    return
            except httpx.TransportError:
                pass
            time.sleep(.5)
        raise TimeoutError("native server startup exceeded four minutes")

    @classmethod
    def stop_server(cls):
        import signal
        if cls.proc.poll() is None:
            os.killpg(cls.proc.pid,signal.SIGTERM)
            try:
                cls.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(cls.proc.pid,signal.SIGKILL)
                cls.proc.wait(timeout=10)
        cls.log.flush()
        cls.log.seek(0)
        data=cls.log.read()
        print("---- actual native server log (last 24000 chars) ----",flush=True)
        print(data[-24000:],flush=True)

    def request_body(self,idx,stream=True,**overrides):
        # A forced single token demonstrates real CPU model/engine/server
        # integration. We intentionally test length rather than claim the
        # tiny fixture learned when to stop or learned tool semantics.
        payload={"model":"xlam-tiny-fixture","messages":[{"role":"user","content":"hello"}],
                 "tools":TOOLS,"tool_choice":"auto","stream":stream,"temperature":0,
                 "max_tokens":1,"allowed_token_ids":[idx],"ignore_eos":True}
        payload.update(overrides)
        return payload

    def stream(self,idx,**overrides):
        data=[]
        with self.client.stream("POST","/v1/chat/completions",
                                json=self.request_body(idx,**overrides)) as response:
            if response.status_code!=200:
                self.fail(f"native HTTP {response.status_code}: {response.read()[:2000]!r}")
            self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
            for line in response.iter_lines():
                if line.startswith("data: "):
                    data.append(line[6:])
        self.assertEqual(data.count("[DONE]"),1)
        self.assertEqual(data[-1],"[DONE]")
        return [json.loads(x) for x in data[:-1]]

    def test_native_model_sse_and_full_response(self):
        for idx in (5,6,7):
            with self.subTest(token=idx):
                events=self.stream(idx,stream_options={"include_usage":True})
                self.assertEqual(collect(events),({0:"f",1:"g"},
                    {0:{"nested":{"name":"inner","value":2}},1:{}},["length"],""))
                self.assertEqual(events[-1]["usage"]["completion_tokens"],1)
                response=self.client.post("/v1/chat/completions",json=self.request_body(idx,stream=False))
                self.assertEqual(response.status_code,200,response.text[:1500])
                choice=response.json()["choices"][0]
                self.assertEqual(choice["finish_reason"],"length")
                self.assertEqual([(c["function"]["name"],json.loads(c["function"]["arguments"]))
                                  for c in choice["message"]["tool_calls"]],
                                 [("f",{"nested":{"name":"inner","value":2}}),("g",{})])

    def test_native_auth_validation_and_no_tool(self):
        unauth=httpx.post(str(self.client.base_url)+"/v1/chat/completions",json=self.request_body(5),
                          timeout=5,trust_env=False)
        self.assertEqual(unauth.status_code,401)
        invalid=self.client.post("/v1/chat/completions",json={"model":"xlam-tiny-fixture","messages":"invalid"})
        self.assertIn(invalid.status_code,(400,422))
        # The real WordLevel incremental detokenizer adds a separating
        # space after the rendered prompt. Preserve it exactly in no-tool
        # and plain-content paths rather than stripping the generated text.
        for idx,choice in ((5,"none"),(9,"auto")):
            plain=" "+OUTPUTS[idx-5]
            self.assertEqual(collect(self.stream(idx,tool_choice=choice)),({}, {}, ["length"],plain))
            full=self.client.post("/v1/chat/completions",
                json=self.request_body(idx,stream=False,tool_choice=choice))
            self.assertEqual(full.status_code,200,full.text[:1500])
            self.assertEqual(full.json()["choices"][0]["message"]["content"],plain)
        self.assertEqual(collect(self.stream(5,parallel_tool_calls=False)),
                         ({0:"f"},{0:{"nested":{"name":"inner","value":2}}},["length"],""))

    def test_native_stop_and_truncated_wrapper(self):
        # A real generated token contains a complete array but no wrapper
        # closer. Length is retained; a normal stop must emit an error.
        self.assertEqual(collect(self.stream(8))[2],["length"])
        text=OUTPUTS[3]
        events=self.stream(8,max_tokens=4,stop=[text],include_stop_str_in_output=True)
        self.assertTrue(any("error" in event for event in events),events)
        self.assertFalse(any(c.get("finish_reason") in {"stop","tool_calls"}
                             for e in events for c in e.get("choices",[])),events)

if __name__=="__main__":
    unittest.main(failfast=True)
