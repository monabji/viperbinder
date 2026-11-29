#!/usr/bin/env python3
"""ESM-2 pseudo-likelihood for designed binder sequences.

A single forward pass of esm2_t33_650M_UR50D gives, at each position, the
probability of the wild-type residue given the rest of the sequence. The mean
log-probability is a sequence-naturalness proxy used in the stability score.
It is not a folding free energy and is labelled as a proxy in the app.

Output: data/esm_scores.json
  { "<design_id>": {"mean_log_likelihood": -2.31, "perplexity": 10.1, "length": 91},
    "_by_sequence": { "<sha1>": ... } }
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    import esm

    run = sorted((ROOT / "runs").glob("20*"))[-1]
    designs = json.loads((run / "designs" / "designs.json").read_text())
    if not designs:
        print("no designs")
        return 1

    print("loading ESM-2 650M", flush=True)
    model, alphabet = esm.pretrained.esm2_t33_650M_UR50D()
    model = model.eval().cuda()
    batch_converter = alphabet.get_batch_converter()

    out: dict[str, dict] = {"_by_sequence": {}}
    by_seq: dict[str, dict] = {}
    for i, d in enumerate(designs, 1):
        seq = d["sequence"]
        key = hashlib.sha1(seq.encode()).hexdigest()
        if key in by_seq:
            out[d["design_id"]] = by_seq[key]
            continue
        _, _, tokens = batch_converter([("x", seq)])
        tokens = tokens.cuda()
        with torch.no_grad():
            logits = model(tokens)["logits"]
        logp = torch.log_softmax(logits.float(), dim=-1)
        target = tokens[0, 1 : len(seq) + 1]
        ll = logp[0, : len(seq)].gather(1, target[:, None]).mean().item()
        rec = {
            "mean_log_likelihood": round(float(ll), 4),
            "perplexity": round(float(math.exp(-ll)), 3),
            "length": len(seq),
            "model": "esm2_t33_650M_UR50D",
        }
        by_seq[key] = rec
        out[d["design_id"]] = rec
        if i % 10 == 0 or i == len(designs):
            print(f"  {i}/{len(designs)} mean_ll={ll:.3f}", flush=True)

    out["_by_sequence"] = by_seq
    (ROOT / "data" / "esm_scores.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {ROOT / 'data' / 'esm_scores.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
