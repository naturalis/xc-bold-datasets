#!/usr/bin/env python3
"""Perch v2 (or BirdNET) embeddings for data/recordings.parquet -> embeddings/recordings_<backend>.parquet

    pip install perch-hoplite tensorflow   # first: it pins librosa < 0.12
    pip install pyarrow soundfile
    python scripts/embed_audio.py --dataset . [--backend perch_v2_cpu] [--limit 500] [--max-seconds 60]

Downloads each recording's audio_url once into cache/audio/ (1 request/second by default; be polite to xeno-canto),
embeds 5 s windows and mean-pools them per recording. Re-runs skip cached audio and existing embeddings.
Audio licences are mostly CC BY-NC-SA: check training_use before any non-research use.
Output columns: record_id, model, dim, n_windows, embedding (list<float32>).
"""
import argparse
import time
import urllib.request
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

UA = "xc-bold-argentina/0.1 (research)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=".")
    ap.add_argument("--backend", default="perch_v2_cpu", help="perch_v2_cpu | perch_v2_gpu | perch_v2_onnx | birdnet_V2.4")
    ap.add_argument("--limit", type=int, default=None, help="only the first N recordings (by record_id), for a trial run")
    ap.add_argument("--split", default=None, help="train | val | test")
    ap.add_argument("--max-seconds", type=float, default=60)
    ap.add_argument("--delay", type=float, default=1.0)
    a = ap.parse_args()
    ds = Path(a.dataset)
    recs = pq.read_table(ds / "data" / "recordings.parquet", columns=["record_id", "audio_url", "split"]).to_pylist()
    recs = sorted([r for r in recs if r["audio_url"] and (a.split is None or r["split"] == a.split)], key=lambda r: r["record_id"])
    if a.limit:
        recs = recs[: a.limit]
    out = ds / "embeddings" / f"recordings_{a.backend}.parquet"
    done = {}
    if out.exists():
        done = {r["record_id"]: r for r in pq.read_table(out).to_pylist()}

    import librosa
    from perch_hoplite.zoo import model_configs
    model = model_configs.load_model_by_name(a.backend)
    sr = int(getattr(model, "sample_rate", 32000))
    cache = ds / "cache" / "audio"; cache.mkdir(parents=True, exist_ok=True)
    schema = pa.schema([("record_id", pa.string()), ("model", pa.string()), ("dim", pa.int32()), ("n_windows", pa.int32()),
                        ("embedding", pa.list_(pa.float32()))])
    todo = [r for r in recs if r["record_id"] not in done]
    print(f"{len(done)} done, {len(todo)} to embed with {a.backend}")
    for i, r in enumerate(todo, 1):
        f = cache / (r["record_id"].replace(":", "_") + Path(r["audio_url"].split("?")[0]).suffix)
        try:
            if not f.exists():
                req = urllib.request.Request(r["audio_url"], headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    f.write_bytes(resp.read())
                time.sleep(a.delay)
            y, _ = librosa.load(str(f), sr=sr, mono=True, duration=a.max_seconds)
            if len(y) < sr:
                continue
            e = model.embed(y.astype(np.float32)).embeddings          # [frames, channels, features]
            e2 = e.reshape(-1, e.shape[-1])
            done[r["record_id"]] = {"record_id": r["record_id"], "model": a.backend, "dim": int(e2.shape[-1]),
                                    "n_windows": int(e.shape[0]), "embedding": e2.mean(0).astype(np.float32).tolist()}
        except Exception as ex:
            print(f"  skip {r['record_id']}: {ex}")
        if i % 50 == 0 or i == len(todo):
            pq.write_table(pa.Table.from_pylist(list(done.values()), schema=schema), out)
            print(f"  {i}/{len(todo)} (saved)")
    print(f"wrote {len(done)} embeddings to {out}")


if __name__ == "__main__":
    main()
