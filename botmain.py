#!/usr/bin/env python3

# botmain.py: Bot lifecycle management
# Monitors EQ connection and handles timed restarts
# Extracted from https://github.com/GontikR99/r99info

import asyncio
import chat
import eqcmd
import eqlog
import logging
import conf
import os

_logger = logging.getLogger("botmain")

# Flag to trigger graceful shutdown
_SHOULD_DIE = False


async def _timer():
    """
    TIMED RESTART:
    Even if everything is working, restart after RELOG_DURATION seconds.
    This helps recover from Discord connection issues that can't be detected.
    """
    global _SHOULD_DIE
    await asyncio.sleep(conf.RELOG_DURATION)
    _SHOULD_DIE = True


async def main():
    # Start the restart timer
    asyncio.ensure_future(_timer())

    _logger.info("Initializing eqlog")
    await eqlog.init(conf.EQ_DIR)

    _logger.info("Initializing eqcmd")
    await eqcmd.init()
    await eqcmd.wait_for_ready()

    _logger.info("Connecting to Discord")
    await chat.init(conf.TOKEN)

    _logger.info("Bot initialized and running")

    try:
        # Main loop: check connection state and restart timer
        # Exits when EQ disconnects (is_ready() returns False) or timer expires
        while eqcmd.is_ready() and not _SHOULD_DIE:
            await asyncio.sleep(1)
    except:
        _logger.error("Unexpected error", exc_info=True)
    finally:
        _logger.fatal("Exiting now", exc_info=True)
        # Force exit - relogger.py will restart us
        os._exit(1)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s | %(name)s | %(msg)s")
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())
