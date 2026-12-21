"""Actual vLLM release CPU loader and inference on isolated indexed shards.

This is an independent opt-in staging adapter, not an upstream loader patch.
The fixture is small/stable/local and is never published. It verifies real
safetensors payloads, native lazy/eager/threaded iterators and model logits.
"""
from collections import Counter
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from strict_safetensors_index import IndexIntegrityError, strict_allowlist

INDEX="model.safetensors.index.json"
PINS={
    "vllm/model_executor/model_loader/weight_utils.py":"f79dca78d46b2ed4b9e653a4343423b74c82448c",
    "vllm/model_executor/model_loader/default_loader.py":"00ced5f33538dafd55c72d3ccdc09fb1431b4614",
}

def verify_release():
    dist=distribution("vllm")
    if dist.version not in {"0.35.0","0.35.0+cpu"}:
        raise RuntimeError(f"unexpected release {dist.version}")
    for path,sha in PINS.items():
        raw=dist.locate_file(path).read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()!=sha:
            raise RuntimeError(f"release source mismatch: {path}")
    print(f"Native {dist.version}: loader and weight utility release pins verified",flush=True)


def stage_checkpoint(source,destination,paths):
    """Materialize only declared tensors into a new private fixture directory."""
    from safetensors import safe_open
    from safetensors.torch import save_file
    allow=strict_allowlist(source,INDEX,paths,safe_open)
    if allow is None:
        raise IndexIntegrityError("indexed fixture required")
    root=source.resolve()
    destination.mkdir(exist_ok=False)
    try:
        # Only known local, non-code metadata files. No symlink/remote code.
        for name in ("config.json","generation_config.json","tokenizer.json",
                     "tokenizer_config.json","special_tokens_map.json","chat_template.jinja",INDEX):
            item=source/name
            if item.exists():
                if item.is_symlink() or not item.is_file():
                    raise IndexIntegrityError(f"unsafe metadata: {name}")
                shutil.copyfile(item,destination/name)
        for raw,names in allow.items():
            rel=Path(raw).resolve().relative_to(root)
            output=destination/rel
            output.parent.mkdir(parents=True,exist_ok=True)
            with safe_open(raw,framework="pt",device="cpu") as header:
                values={name:header.get_tensor(name).clone() for name in sorted(names)}
            save_file(values,str(output),metadata={"format":"pt"})
        staged=[str(destination/Path(p).resolve().relative_to(root)) for p in paths]
        strict_allowlist(destination,INDEX,staged,safe_open)
        return staged
    except BaseException:
        shutil.rmtree(destination)
        raise


class NativeShardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("VLLM_CPU_KVCACHE_SPACE","1")
        os.environ.setdefault("VLLM_CPU_OMP_THREADS_BIND","nobind")
        os.environ.setdefault("OMP_NUM_THREADS","2")
        os.environ.setdefault("VLLM_CPU_CI_ENV","1")
        os.environ.setdefault("HF_HUB_OFFLINE","1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE","1")
        verify_release()

    def test_native_iterators_and_inference(self):
        import torch
        from safetensors.torch import save_file
        from tokenizers import Tokenizer,models,pre_tokenizers
        from transformers import LlamaConfig,LlamaForCausalLM,PreTrainedTokenizerFast
        from vllm.model_executor.model_loader.weight_utils import (
            safetensors_weights_iterator,multi_thread_safetensors_weights_iterator,
            filter_duplicate_safetensors_files,
        )
        from vllm import LLM,SamplingParams

        with tempfile.TemporaryDirectory(prefix="vllm-native-shards-") as tmp:
            root=Path(tmp); source=root/"source"; source.mkdir()
            stage=root/"stage"
            torch.manual_seed(7)
            config=LlamaConfig(vocab_size=16,hidden_size=128,intermediate_size=256,
                num_hidden_layers=1,num_attention_heads=2,num_key_value_heads=1,
                max_position_embeddings=128,bos_token_id=1,eos_token_id=2,pad_token_id=0,
                tie_word_embeddings=False)
            reference=LlamaForCausalLM(config).eval()
            config.architectures=["LlamaForCausalLM"]
            config.save_pretrained(source)
            vocab={"<pad>":0,"<bos>":1,"<eos>":2,"<unk>":3,"hello":4}
            vocab.update({f"word{i}":i for i in range(5,16)})
            raw=Tokenizer(models.WordLevel(vocab,unk_token="<unk>"));raw.pre_tokenizer=pre_tokenizers.Whitespace()
            tok=PreTrainedTokenizerFast(tokenizer_object=raw,bos_token="<bos>",
                eos_token="<eos>",pad_token="<pad>",unk_token="<unk>")
            tok.save_pretrained(source)
            expected={k:v.detach().contiguous().clone() for k,v in reference.state_dict().items()}
            keys=sorted(expected)
            a,b=keys[:len(keys)//2],keys[len(keys)//2:]
            p1,p2=(source/"model-00001-of-00002.safetensors",source/"model-00002-of-00002.safetensors")
            map_={**dict.fromkeys(a,p1.name),**dict.fromkeys(b,p2.name)}
            (source/INDEX).write_text(json.dumps({"metadata":{"total_size":sum(t.numel()*t.element_size() for t in expected.values())},"weight_map":map_}))
            save_file({k:expected[k] for k in a},str(p1),metadata={"format":"pt"})
            save_file({**{k:expected[k] for k in b},a[0]:torch.full_like(expected[a[0]],99),
                       "unexpected.weight":torch.ones(1)},str(p2),metadata={"format":"pt"})
            paths=[str(p1),str(p2)]
            selected=filter_duplicate_safetensors_files(paths,str(source),INDEX)
            self.assertEqual(set(selected),set(paths))
            stock=list(safetensors_weights_iterator(selected,False,safetensors_load_strategy="lazy"))
            self.assertEqual(Counter(k for k,_ in stock)[a[0]],2)
            self.assertIn("unexpected.weight",dict(stock))
            # Reproduce missing assignment before any native model execution.
            save_file({k:expected[k] for k in b[1:]},str(p2),metadata={"format":"pt"})
            with self.assertRaisesRegex(IndexIntegrityError,"missing declared tensors"):
                stage_checkpoint(source,root/"rejected",selected)
            self.assertFalse((root/"rejected").exists())
            save_file({**{k:expected[k] for k in b},a[0]:torch.full_like(expected[a[0]],99),
                       "unexpected.weight":torch.ones(1)},str(p2),metadata={"format":"pt"})
            staged=stage_checkpoint(source,stage,selected)
            for backend,items in (
                ("lazy",safetensors_weights_iterator(staged,False,safetensors_load_strategy="lazy")),
                ("eager",safetensors_weights_iterator(staged,False,safetensors_load_strategy="eager")),
                ("threaded",multi_thread_safetensors_weights_iterator(staged,False,max_workers=2))):
                with self.subTest(backend=backend):
                    rows=list(items)
                    self.assertEqual(Counter(k for k,_ in rows),Counter(expected.keys()))
                    for name,tensor in rows:
                        torch.testing.assert_close(tensor,expected[name],rtol=0,atol=0)
            prompt=[1,4]
            with torch.no_grad():
                logits=reference(torch.tensor([prompt])).logits[0,-1]
                expected_id=int(logits.argmax())
                expected_logprob=float(torch.log_softmax(logits,dim=-1)[expected_id])
            # Tiny real native model, greedy token not forced.
            engine=LLM(model=str(stage),tokenizer=str(stage),runner="generate",
                       convert="none",dtype="float32",
                       max_model_len=64,max_num_seqs=1,enforce_eager=True,
                       trust_remote_code=False,disable_log_stats=True)
            self.assertIn("LlamaForCausalLM",engine.llm_engine.model_config.architectures)
            outputs=engine.generate([{"prompt_token_ids":prompt}],
                    SamplingParams(temperature=0,max_tokens=1,ignore_eos=True,logprobs=1),
                    use_tqdm=False)
            output=outputs[0].outputs[0]
            self.assertEqual(list(output.token_ids),[expected_id])
            observed=output.logprobs[0][expected_id].logprob
            self.assertAlmostEqual(observed,expected_logprob,delta=0.005)
            print(f"Native greedy CPU model token {expected_id}; HF logprob {expected_logprob:.6f}, vLLM {observed:.6f}",flush=True)

if __name__=="__main__":
    unittest.main(failfast=True)
