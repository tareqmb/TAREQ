"""Execution log: one entry for every step an agent takes."""
from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import datetime, timezone


class RunLog:
    def __init__(self):
        self.entries: list[dict] = []
        self.started = time.perf_counter()

    def add(self, agent: str, action: str, detail: str, status: str = "ok", ms: float = 0.0, **extra):
        self.entries.append({
            "step": len(self.entries) + 1,
            "time_utc": datetime.now(timezone.utc).strftime("%H:%M:%S"),
            "agent": agent,
            "action": action,
            "detail": detail,
            "status": status,
            "ms": round(ms, 1),
            **extra,
        })

    @contextmanager
    def step(self, agent: str, action: str):
        """Time a step. The caller sets holder['detail'] and optionally holder['status']."""
        holder = {"detail": "", "status": "ok"}
        t = time.perf_counter()
        try:
            yield holder
        except Exception as e:  # logged, then re-raised
            holder["status"] = "error"
            holder["detail"] = f"{type(e).__name__}: {e}"
            self.add(agent, action, holder["detail"], "error", (time.perf_counter() - t) * 1000)
            raise
        self.add(agent, action, holder["detail"], holder["status"], (time.perf_counter() - t) * 1000)

    @property
    def total_ms(self) -> float:
        return round((time.perf_counter() - self.started) * 1000, 1)
