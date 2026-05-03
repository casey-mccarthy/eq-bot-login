#!/usr/bin/env python3

# main_idle.py: in-game idle loop for the hands-off relogger.
#
# relogger.py finishes when the character is loaded into the world. Then this
# process is spawned. It does NOT send any input to EQ. It only:
#   1. Tails the EQ log (eqlog) so we can detect disconnects.
#   2. Forwards log lines to the configured webhook (forwarder).
#   3. Serves the live screenshot for monitoring (webserver).
#   4. Optionally pings a Discord webhook on login/disconnect (alerter).
#
# When eqcmd.is_ready() flips to False (60s of log silence => disconnect), or
# RELOG_DURATION elapses as a hard cycle safety net, this process exits with
# code 1 and relogger.py begins the cycle again.

import asyncio
import logging
import os

import conf
import alerter
import eqcmd
import eqlog
import forwarder
import webserver

_logger = logging.getLogger("main_idle")

_SHOULD_DIE = False


async def _hard_cycle_timer():
    global _SHOULD_DIE
    await asyncio.sleep(conf.RELOG_DURATION)
    _logger.info("RELOG_DURATION elapsed, requesting cycle restart")
    _SHOULD_DIE = True


async def main():
    asyncio.ensure_future(_hard_cycle_timer())

    _logger.info("Initializing eqlog")
    await eqlog.init(conf.EQ_DIR)

    _logger.info("Initializing eqcmd (disconnect detector)")
    await eqcmd.init()

    _logger.info("Starting log forwarder")
    await forwarder.init()

    _logger.info("Starting webserver")
    await webserver.init()

    _logger.info("Waiting for first log line (proves we are in-world)")
    await eqcmd.wait_for_ready()

    _logger.info("In-world; idling until disconnect")
    await alerter.notify_login()

    try:
        while eqcmd.is_ready() and not _SHOULD_DIE:
            await asyncio.sleep(1)
    finally:
        if not eqcmd.is_ready():
            _logger.warning("Disconnect detected")
            await alerter.notify_disconnect()
        os._exit(1)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s | %(name)s | %(msg)s",
    )
    asyncio.run(main())
