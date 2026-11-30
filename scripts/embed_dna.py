#!/usr/bin/env python3
"""DNABERT-S embeddings for data/sequences.parquet -> embeddings/sequences_dnabert_s.parquet

    pip install torch transformers einops pyarrow
    python scripts/embed_dna.py --dataset .  [--batch 16] [--device cuda]

Model: zhihan1996/DNABERT-S (Hugging Face, needs trust_remote_code=True). Mean-pooled last hidden state (768-d), as in
the model card. Sequences are the cleaned COI barcodes (upper-case, gaps removed, end Ns trimmed); internal Ns are kept.
Output columns: sequence_id, seq_md5, model, dim, embedding (list<float32>). Identical sequences (same seq_md5) are embedded once.
"""
import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

MODEL = "zhihan1996/DNABERT-S"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=".")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default=None)
    ap.add_argument("--max-length", type=int, default=512, help="tokens; COI barcodes (~650 bp) fit comfortably")
    ap.add_argument("--marker", default="COI-5P", help="only embed sequences of this marker ('' for all)")
    a = ap.parse_args()

    import torch
    from transformers import AutoModel, AutoTokenizer
    dev = a.device or ("cuda" if torch.cuda.is_available() else "cpu")
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    model = AutoModel.from_pretrained(MODEL, trust_remote_code=True).to(dev).eval()

    t = pq.read_table(Path(a.dataset) / "data" / "sequences.parquet", columns=["sequence_id", "seq_md5", "sequence", "marker"]).to_pylist()
    if a.marker:
        t = [r for r in t if r["marker"] == a.marker]
    uniq = {}
    for r in t:
        if r["sequence"]:
            uniq.setdefault(r["seq_md5"], r["sequence"])
    keys = list(uniq)
    emb = {}
    with torch.no_grad():
        for i in range(0, len(keys), a.batch):
            ks = keys[i:i + a.batch]
            enc = tok([uniq[k] for k in ks], return_tensors="pt", padding=True, truncation=True, max_length=a.max_length).to(dev)
            hidden = model(enc["input_ids"], attention_mask=enc["attention_mask"])[0]           # [B, L, 768]
            mask = enc["attention_mask"].unsqueeze(-1).float()
            mean = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)                              # mean over real tokens
            for k, v in zip(ks, mean.float().cpu().numpy()):
                emb[k] = v.tolist()
            print(f"{min(i + a.batch, len(keys))}/{len(keys)}", flush=True)

    rows = [{"sequence_id": r["sequence_id"], "seq_md5": r["seq_md5"], "model": MODEL, "dim": len(emb[r["seq_md5"]]),
             "embedding": emb[r["seq_md5"]]} for r in t if r["seq_md5"] in emb]
    out = Path(a.dataset) / "embeddings"; out.mkdir(exist_ok=True)
    schema = pa.schema([("sequence_id", pa.string()), ("seq_md5", pa.string()), ("model", pa.string()), ("dim", pa.int32()),
                        ("embedding", pa.list_(pa.float32()))])
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), out / "sequences_dnabert_s.parquet")
    print(f"wrote {len(rows)} embeddings ({len(emb)} unique sequences) to {out / 'sequences_dnabert_s.parquet'}")


if __name__ == "__main__":
    main()
