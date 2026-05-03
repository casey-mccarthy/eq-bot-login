# forwarder.py: ship EQ log lines to a remote HTTP webhook.
#
# Subscribes to eqlog as a LogTap, batches lines, and POSTs JSON. A dead webhook
# never propagates an error back into the main loop -- the relogger has to keep
# running even if the collector is down.

import asyncio
import logging
import socket
from datetime import datetime, timezone

import aiohttp

import conf
import eqlog

_LOGGER = logging.getLogger("forwarder")

_BATCH_MAX_LINES = 50
_BATCH_FLUSH_SECONDS = 1.0
_INITIAL_BACKOFF = 2.0
_MAX_BACKOFF = 60.0


async def _post(session, payload):
    backoff = _INITIAL_BACKOFF
    while True:
        try:
            async with session.post(
                conf.LOG_WEBHOOK_URL,
                json=payload,
                headers=conf.LOG_WEBHOOK_HEADERS or {},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if 200 <= resp.status < 300:
                    return
                _LOGGER.warning("Webhook returned %s, retrying", resp.status)
        except Exception as exc:
            _LOGGER.warning("Webhook POST failed (%s), retrying in %.1fs", exc, backoff)
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, _MAX_BACKOFF)


async def _run():
    host = socket.gethostname()
    async with aiohttp.ClientSession() as session:
        with eqlog.tap() as tap:
            while True:
                first = await tap.next_line()
                batch = [first]
                deadline = asyncio.get_event_loop().time() + _BATCH_FLUSH_SECONDS
                while len(batch) < _BATCH_MAX_LINES:
                    remaining = deadline - asyncio.get_event_loop().time()
                    if remaining <= 0:
                        break
                    try:
                        line = await asyncio.wait_for(tap.next_line(), timeout=remaining)
                        batch.append(line)
                    except asyncio.TimeoutError:
                        break

                payload = {
                    "host": host,
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "lines": batch,
                }
                try:
                    await _post(session, payload)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    _LOGGER.exception("Forwarder batch dropped")


_is_init = False


async def init():
    global _is_init
    if _is_init:
        return
    _is_init = True
    if not getattr(conf, "LOG_WEBHOOK_URL", None):
        _LOGGER.info("LOG_WEBHOOK_URL not set; forwarder disabled")
        return
    asyncio.ensure_future(_run())
