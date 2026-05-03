# alerter.py: tiny optional Discord webhook for login/disconnect/error events.
# No discord.py dependency -- a plain aiohttp POST to a webhook URL.
# All functions are no-ops when DISCORD_WEBHOOK_URL is empty.

import logging
import socket

import aiohttp

import conf

_LOGGER = logging.getLogger("alerter")


def _enabled() -> bool:
    return bool(getattr(conf, "DISCORD_WEBHOOK_URL", "") or "")


async def _send(content: str):
    if not _enabled():
        return
    payload = {"content": "[%s] %s" % (socket.gethostname(), content)}
    try:
        async with aiohttp.ClientSession() as s:
            await s.post(
                conf.DISCORD_WEBHOOK_URL,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            )
    except Exception as exc:
        _LOGGER.warning("Discord alert failed: %s", exc)


async def notify_login():
    await _send(":white_check_mark: logged in")


async def notify_disconnect():
    await _send(":warning: disconnected, will relog")


async def notify_error(msg: str):
    await _send(":x: error: " + msg)
