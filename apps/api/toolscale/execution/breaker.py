from __future__ import annotations

import time


class CircuitBreaker:
    def __init__(self, threshold: int = 5, cooldown: float = 30.0):
        self.threshold = threshold
        self.cooldown = cooldown
        self.fails: dict[str, int] = {}
        self.opened: dict[str, float] = {}

    def allow(self, key: str) -> bool:
        t = self.opened.get(key)
        if t is None:
            return True
        if time.time() - t >= self.cooldown:
            self.opened.pop(key, None)
            self.fails[key] = self.threshold - 1
            return True
        return False

    def success(self, key: str) -> None:
        self.fails[key] = 0
        self.opened.pop(key, None)

    def failure(self, key: str) -> None:
        self.fails[key] = self.fails.get(key, 0) + 1
        if self.fails[key] >= self.threshold:
            self.opened[key] = time.time()
