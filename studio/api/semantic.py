"""384-dimensional normalized sentence embeddings, versioned with transcript."""

import sys, json, hashlib
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

root = Path(__file__).resolve().parents[1] / "Search"
opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
session = ort.InferenceSession(
    str(root / "model_quantized.onnx"),
    sess_options=opts,
    providers=["CPUExecutionProvider"],
)
tok = Tokenizer.from_file(str(root / "tokenizer.json"))
tok.enable_padding()
tok.enable_truncation(max_length=128)


def encode(texts):
    vectors = []
    for i in range(0, len(texts), 12):
        batch = tok.encode_batch(texts[i : i + 12])
        data = {
            name: np.array([getattr(x, attr) for x in batch], dtype="int64")
            for name, attr in [
                ("input_ids", "ids"),
                ("token_type_ids", "type_ids"),
                ("attention_mask", "attention_mask"),
            ]
        }
        hidden = session.run(
            None, {x.name: data[x.name] for x in session.get_inputs()}
        )[0]
        masks = data["attention_mask"][:, :, None]
        v = (hidden * masks).sum(1) / np.maximum(masks.sum(1), 1)
        vectors.append(v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6))
    return np.vstack(vectors).astype("float32")


if __name__ == "__main__":
    folder = Path.cwd()
    req = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
    texts = req["texts"]
    code = hashlib.sha256(json.dumps(texts).encode()).hexdigest()[:14]
    file = folder / ("embeddings-minilm-v1-" + code + ".npy")
    if file.exists():
        matrix = np.load(file, allow_pickle=False)
    else:
        matrix = encode(texts)
        tmp = file.with_suffix(".part.npy")
        np.save(tmp, matrix)
        tmp.replace(file)
    print(
        json.dumps(
            (matrix @ encode([req["query"]])[0]).round(4).tolist()
            if req["query"]
            else []
        )
    )
