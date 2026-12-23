"""Synthetic customer traffic against an environment's checkout endpoint (seeded, reproducible)."""
from __future__ import annotations

import json
import random
from concurrent.futures import ThreadPoolExecutor

from .shadow import post


def bodies(n: int, seed: int, coupon_rate: float = 0.5) -> list[str]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        b = dict(sku=f"sku{rng.randint(1, 20)}", qty=rng.randint(1, 3))
        if rng.random() < coupon_rate:
            b["coupon"] = {"pct": rng.choice([5, 10, 20])}
        out.append(json.dumps(b))
    return out


def run(port: int, n: int, seed: int, workers: int = 6):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda b: post(port, b), bodies(n, seed)))
