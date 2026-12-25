"""Small CPU inference batches for the free hosting tier."""
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
import onnxruntime as ort

MODELS = {
    "encoder": ("Qdrant/bge-small-en-v1.5-onnx-Q", "model_optimized.onnx"),
    "reranker": ("Xenova/ms-marco-MiniLM-L-6-v2", "onnx/model_quantized.onnx"),
}

class Model:
    def __init__(self, kind):
        folder = Path(".cache/compact") / kind
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        self.session = ort.InferenceSession(str(folder / MODELS[kind][1]), options, providers=["CPUExecutionProvider"])

    def run(self, text, other=None):
        tokens = self.tokenizer.encode(text, other)
        fields = dict(input_ids=tokens.ids, attention_mask=tokens.attention_mask, token_type_ids=tokens.type_ids)
        return self.session.run(None,{i.name:np.asarray([fields[i.name]],dtype=np.int64) for i in self.session.get_inputs()})[0]

    def passage_embed(self, texts):
        for text in texts:
            vector = self.run(text)[0,0]
            yield vector / max(np.linalg.norm(vector),1e-12)

    def query_embed(self, question):
        return self.passage_embed([question])

    def rerank(self, question, texts):
        for text in texts:
            yield self.run(question, text).item()

if __name__ == "__main__":
    from huggingface_hub import hf_hub_download
    for kind,(repo,filename) in MODELS.items():
        for file in ("tokenizer.json",filename):
            hf_hub_download(repo,file,local_dir=".cache/compact/"+kind)
        Model(kind).run("startup check")
