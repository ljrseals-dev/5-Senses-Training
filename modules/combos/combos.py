#!/usr/bin/env python3
"""Try every combination of transformer settings and rank those that fit in GPU memory.

    python combos.py --vram 12
    python combos.py --vram 24 --top 20 --csv results.csv

Memory figures are rough estimates for comparing options, not measurements.
"""
import argparse
import csv
import itertools

AXES = {
    "layers": [4, 6, 8, 12, 16, 24],
    "width": [256, 384, 512, 768, 1024],
    "head_dim": [64, 128],
    "seq": [512, 1024, 2048],
    "batch": [4, 8, 16, 32, 64],
    "precision": ["fp32", "bf16"],
    "checkpoint": [False, True],
}
VOCAB = 32_000


def evaluate(c):
    d, n = c["width"], c["layers"]
    params = VOCAB * d + n * 12 * d * d          # tied embeddings, 4x MLP
    size = 4 if c["precision"] == "fp32" else 2  # bytes per value
    # weights + gradients + two fp32 AdamW moments
    model = params * (size + size + 8)
    activations = c["batch"] * c["seq"] * d * n * 16 * size
    if c["checkpoint"]:
        activations /= 4
    return {
        **c,
        "params_m": round(params / 1e6, 1),
        "mem_gb": round((model + activations) / 1e9, 2),
        "tokens_per_step": c["batch"] * c["seq"],
    }


def search(vram_gb, headroom=0.85):
    for values in itertools.product(*AXES.values()):
        c = dict(zip(AXES, values))
        if c["width"] % c["head_dim"]:
            continue
        row = evaluate(c)
        if row["mem_gb"] <= vram_gb * headroom:
            yield row


def rank(row):
    # Biggest model, then most tokens per step, then no checkpointing, then least memory.
    return (-row["params_m"], -row["tokens_per_step"], row["checkpoint"], row["mem_gb"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vram", type=float, default=12, help="GPU memory in GB")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--csv", help="write every fitting combination to this file")
    args = ap.parse_args()

    rows = sorted(search(args.vram), key=rank)
    if not rows:
        raise SystemExit("Nothing fits. Raise --vram or add smaller values to AXES.")
    print(f"{len(rows)} combinations fit in {args.vram:g} GB")
    keys = list(rows[0])
    print("  ".join(f"{k:>10}" for k in keys))
    for row in rows[: args.top]:
        print("  ".join(f"{str(row[k]):>10}" for k in keys))
    if args.csv:
        with open(args.csv, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
