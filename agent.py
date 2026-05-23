from __future__ import annotations

import asyncio
from threading import Thread

from app.v1.service import PaymentCollectionService


class Agent:
    def __init__(self) -> None:
        self._service = PaymentCollectionService()
        self._loop = asyncio.new_event_loop()
        self._thread = Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def next(self, user_input: str) -> dict[str, str]:
        """Process one user turn and return the message expected by the evaluator."""
        future = asyncio.run_coroutine_threadsafe(
            self._service.next_message(user_input),
            self._loop,
        )
        message = future.result()
        return {"message": message}

    def close(self) -> None:
        if self._loop.is_closed():
            return
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=2)
        self._loop.close()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
