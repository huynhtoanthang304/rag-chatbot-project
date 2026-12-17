"""Download E5 and optionally the multilingual Cross-Encoder."""
import argparse
from huggingface_hub import snapshot_download
from config.settings import ROOT

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cross", action="store_true")
    args = parser.parse_args()
    snapshot_download("intfloat/multilingual-e5-small", local_dir=ROOT / ".models/e5",
                      allow_patterns=["*.json", "model.safetensors", "sentencepiece.bpe.model"],
                      ignore_patterns=["onnx/*", "openvino/*"])
    if args.cross:
        snapshot_download("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", local_dir=ROOT / ".models/reranker",
                          allow_patterns=["*.json", "model.safetensors", "sentencepiece.bpe.model"],
                          ignore_patterns=["onnx/*", "openvino/*"])
