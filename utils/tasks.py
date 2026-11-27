"""Background task runner with thread-safe UI callbacks.

Worker threads never touch Tk. Results are pushed onto a queue that the Tk main
thread drains with `after()`.  A *channel* provides "latest wins" semantics: when
a newer task is submitted on the same channel, results of older ones are dropped
(this replaces the manual request-id counter).
"""
from __future__ import annotations

import logging
import queue
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class TaskRunner:
    POLL_MS = 40

    def __init__(self, root, max_workers: int = 4):
        self._root = root
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="skyview")
        self._queue: "queue.Queue" = queue.Queue()
        self._channels: dict = {}
        self._closed = False
        self._after_id: Optional[str] = None
        self._poll()

    def submit(self, fn: Callable, *args,
               on_success: Optional[Callable] = None,
               on_error: Optional[Callable] = None,
               channel: Optional[str] = None) -> None:
        token = None
        if channel is not None:
            token = self._channels.get(channel, 0) + 1
            self._channels[channel] = token

        def work():
            try:
                result = fn(*args)
            except BaseException as exc:  # noqa: BLE001 - surfaced to the UI thread
                self._queue.put((on_error, exc, channel, token, True))
            else:
                self._queue.put((on_success, result, channel, token, False))

        if not self._closed:
            self._pool.submit(work)

    def _poll(self) -> None:
        if self._closed:
            return
        try:
            while True:
                cb, payload, channel, token, is_error = self._queue.get_nowait()
                if channel is not None and token != self._channels.get(channel):
                    continue  # superseded by a newer request
                if cb is None:
                    if is_error:
                        logger.warning("Unhandled background error: %r", payload)
                    continue
                try:
                    cb(payload)
                except Exception:  # noqa: BLE001
                    logger.exception("UI callback failed")
        except queue.Empty:
            pass
        try:
            self._after_id = self._root.after(self.POLL_MS, self._poll)
        except Exception:  # window already destroyed
            self._closed = True

    def shutdown(self) -> None:
        self._closed = True
        if self._after_id:
            try:
                self._root.after_cancel(self._after_id)
            except Exception:  # noqa: BLE001
                pass
        self._pool.shutdown(wait=False, cancel_futures=True)
