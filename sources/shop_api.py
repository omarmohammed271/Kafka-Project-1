"""The outside world: an online shop's orders API. Ready-made, you don't write this.

It behaves like real APIs do:
* every change to an order (created → paid → shipped → delivered, or cancelled)
  is a new event with a bigger `seq`, and the order's `version` goes up by 1
* ~2% of new orders are garbage (no customer, negative amount, unknown status...)
* ~10% of calls return HTTP 503

Run:   uvicorn sources.shop_api:app --port 8000
Look:  http://localhost:8000/events?after=0&limit=3
"""

from __future__ import annotations

import os
import random
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

NEXT = {"created": ["paid", "cancelled"], "paid": ["shipped"], "shipped": ["delivered"]}
NAMESPACE = uuid.UUID("6f1d3c2e-8a4b-4c1e-9f2a-0b7d5e3c1a90")


class Shop:
    def __init__(self, rate: float, error_rate: float, bad_ratio: float, seed: int) -> None:
        self.rate, self.error_rate, self.bad_ratio = rate, error_rate, bad_ratio
        self.rng = random.Random(seed)
        self.lock = threading.Lock()
        self.events: list[dict[str, Any]] = []  # the feed, ordered by seq
        self.orders: dict[str, dict[str, Any]] = {}  # latest state of every order
        self.bad: set[str] = set()  # event_ids that are garbage on purpose
        self.paused = False

    def _event(self, order: dict[str, Any], bad: bool) -> None:
        event = dict(order)
        event["event_id"] = str(uuid.uuid5(NAMESPACE, f"{order['order_id']}:{order['version']}"))
        event["seq"] = len(self.events) + 1
        event["updated_at"] = datetime.now(UTC).isoformat(timespec="milliseconds")
        if bad:
            kind = self.rng.choice(["customer", "amount", "status", "currency", "type"])
            if kind == "customer":
                event["customer_id"] = None
            elif kind == "amount":
                event["amount"] = -abs(event["amount"])
            elif kind == "status":
                event["status"] = "unknown"
            elif kind == "currency":
                event["currency"] = "XXX"
            else:
                event["amount"] = "two hundred"
            self.bad.add(event["event_id"])
        self.events.append(event)

    def tick(self, n: int = 1) -> None:
        with self.lock:
            for _ in range(n):
                movable = [o for o in self.orders.values() if o["status"] in NEXT]
                if movable and self.rng.random() < 0.6:
                    order = self.rng.choice(movable)
                    order["status"] = self.rng.choice(NEXT[order["status"]])
                    order["version"] += 1
                    self._event(order, bad=False)
                else:
                    order = {
                        "order_id": f"O{len(self.orders) + 1:06d}",
                        "customer_id": f"C{self.rng.randint(1, 500):04d}",
                        "status": "created",
                        "amount": round(self.rng.uniform(50, 5000), 2),
                        "currency": "EGP",
                        "version": 1,
                    }
                    self.orders[order["order_id"]] = order
                    self._event(order, bad=self.rng.random() < self.bad_ratio)


def create_app(rate: float | None = None, error_rate: float | None = None, seed: int = 7) -> FastAPI:
    shop = Shop(
        rate=float(os.getenv("SHOP_RATE", "10")) if rate is None else rate,
        error_rate=float(os.getenv("SHOP_ERROR_RATE", "0.10")) if error_rate is None else error_rate,
        bad_ratio=float(os.getenv("SHOP_BAD_RATIO", "0.02")),
        seed=seed,
    )
    stop = threading.Event()

    def clock() -> None:  # ~`rate` new events per second
        owed, last = 0.0, time.monotonic()
        while not stop.wait(0.1):
            now = time.monotonic()
            if not shop.paused:
                owed += (now - last) * shop.rate
            last = now
            if owed >= 1:
                shop.tick(int(owed))
                owed -= int(owed)

    @asynccontextmanager
    async def lifespan(_: FastAPI):  # type: ignore[no-untyped-def]
        if shop.rate > 0:
            threading.Thread(target=clock, daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="Fake shop orders API", lifespan=lifespan)

    @app.get("/events")
    def events(after: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000)) -> JSONResponse:
        if shop.rng.random() < shop.error_rate:
            return JSONResponse({"error": "temporarily unavailable"}, status_code=503)
        with shop.lock:
            page = shop.events[after : after + limit]  # seq starts at 1, so seq N is at index N-1
        return JSONResponse({"items": page, "next_cursor": page[-1]["seq"] if page else after})

    # ---- admin: used by tools/audit.py and CI, not by the pipeline ------------
    @app.get("/admin/truth")
    def truth() -> dict[str, Any]:
        with shop.lock:
            latest: dict[str, dict[str, Any]] = {}
            for e in shop.events:
                latest[e["order_id"]] = {"version": e["version"], "event_id": e["event_id"],
                                         "bad": e["event_id"] in shop.bad}
            return {"last_seq": len(shop.events), "orders": latest, "bad_events": sorted(shop.bad)}

    @app.post("/admin/pause")
    def pause() -> dict[str, Any]:
        shop.paused = True
        return {"paused": True, "last_seq": len(shop.events)}

    @app.post("/admin/resume")
    def resume() -> dict[str, bool]:
        shop.paused = False
        return {"paused": False}

    @app.post("/admin/burst")
    def burst(n: int = 100) -> dict[str, int]:
        shop.tick(n)
        return {"last_seq": len(shop.events)}

    return app


app = create_app()
