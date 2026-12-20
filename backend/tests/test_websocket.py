import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from websocket import manager as ws_module
from websocket.manager import ConnectionManager


class FakeSocket:
    def __init__(self, on_send=None):
        self.on_send = on_send
        self.sent = []

    async def send_text(self, message):
        self.sent.append(message)
        if self.on_send:
            self.on_send()


def test_broadcast_survives_client_connecting_mid_send():
    mgr = ConnectionManager()
    mgr.active.add(FakeSocket(on_send=lambda: mgr.active.add(FakeSocket())))
    asyncio.run(mgr.broadcast({"type": "telemetry"}))
    assert len(mgr.active) == 2


def test_broadcast_survives_client_disconnecting_mid_send():
    mgr = ConnectionManager()
    a, b = FakeSocket(), FakeSocket()
    a.on_send = lambda: mgr.disconnect(b)
    b.on_send = lambda: mgr.disconnect(a)
    mgr.active.update({a, b})
    asyncio.run(mgr.broadcast({"type": "telemetry"}))
    assert len(mgr.active) <= 1


def test_simulation_loop_continues_after_a_failed_tick():
    class FlakyEngine:
        ticks = 0

        def tick(self):
            self.ticks += 1
            if self.ticks == 1:
                raise RuntimeError("boom")

        sim_time_s = 0.0
        telemetry = sensor_frame = lambda self: {}
        recent_logs = lambda self, limit: []

    async def scenario():
        engine = FlakyEngine()
        task = asyncio.create_task(ws_module.run_simulation_loop(engine))
        await asyncio.sleep(0.3)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return engine.ticks

    assert asyncio.run(scenario()) > 1
