"""Continuous background customer traffic (for demo, benchmark and recovery verification)."""
from __future__ import annotations

import itertools
import threading
import time

from .loadgen import bodies
from .shadow import post


class Background:
    def __init__(self, port: int, rps: float = 15.0, seed: int = 0):
        self.port, self.interval, self.seed = port, 1.0 / rps, seed
        self._stop = threading.Event(); self._threads = []

    def _loop(self, k):
        for i in itertools.count():
            if self._stop.is_set():
                return
            post(self.port, bodies(1, self.seed * 100000 + k * 10000 + i)[0])
            time.sleep(self.interval * 2)

    def start(self):
        for k in range(2):
            t = threading.Thread(target=self._loop, args=(k,), daemon=True); t.start(); self._threads.append(t)
        return self

    def stop(self):
        self._stop.set()
        for t in self._threads:
            t.join(timeout=5)
