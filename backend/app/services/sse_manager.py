import asyncio
import json
import logging
from typing import Dict, Set

logger = logging.getLogger(__name__)


class SSEManager:
    """Manages real-time Server-Sent Events (SSE) connections for active TMA users."""
    
    def __init__(self):
        # Map telegram_id -> set of asyncio.Queue
        self._connections: Dict[int, Set[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, telegram_id: int) -> asyncio.Queue:
        """Register a new bounded SSE stream queue for a user (prevents RAM leaks on slow clients)."""
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        async with self._lock:
            if telegram_id not in self._connections:
                self._connections[telegram_id] = set()
            self._connections[telegram_id].add(queue)
        logger.info(f"SSE connected for user {telegram_id}. Total listeners: {len(self._connections[telegram_id])}")
        return queue

    async def disconnect(self, telegram_id: int, queue: asyncio.Queue):
        """Unregister an SSE stream queue when client disconnects."""
        async with self._lock:
            if telegram_id in self._connections:
                self._connections[telegram_id].discard(queue)
                if not self._connections[telegram_id]:
                    del self._connections[telegram_id]
        logger.info(f"SSE disconnected for user {telegram_id}.")

    async def send_event(self, telegram_id: int, event: str, data: dict):
        """Send an SSE event to all active connections for a specific user."""
        async with self._lock:
            queues = list(self._connections.get(telegram_id, []))
            
        if not queues:
            return

        payload = f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
        for q in queues:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                logger.warning(f"SSE queue full for {telegram_id}. Discarding oldest message to protect memory.")
                try:
                    _ = q.get_nowait()
                    q.put_nowait(payload)
                except Exception:
                    pass
            except Exception as e:
                logger.error(f"Failed to put SSE event for {telegram_id}: {e}")

    async def broadcast_match_event(self, host_tg_id: int, guest_tg_id: int, event: str, data: dict):
        """Helper to send event to both participants of a match."""
        await asyncio.gather(
            self.send_event(host_tg_id, event, data),
            self.send_event(guest_tg_id, event, data),
            return_exceptions=True
        )


sse_manager = SSEManager()
