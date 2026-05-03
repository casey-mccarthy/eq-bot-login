# eqcmd.py: disconnect detector for the hands-off relogger.
#
# The original module also exposed an in-game command interface (xdotool key/type
# wrappers + CommandTap). Those have been removed: the relogger never sends
# input to EQ once the character is in-world. All this module does now is watch
# the EQ log stream and flip _EQ_READY false when no log line has arrived for 60
# seconds.

import asyncio

import eqlog


async def _expect_io():
    try:
        with eqlog.tap() as t:
            await t.next_line()
    except asyncio.CancelledError:
        pass


_EQ_READY = False


async def _ping_watch():
    global _EQ_READY
    while True:
        f = asyncio.ensure_future(_expect_io())
        try:
            await asyncio.wait_for(f, 60)
            _EQ_READY = True
        except asyncio.TimeoutError:
            _EQ_READY = False


def is_ready():
    return _EQ_READY


async def wait_for_ready():
    while True:
        if is_ready():
            return
        await asyncio.sleep(1)


_is_init = False


async def init():
    global _is_init
    if _is_init:
        return
    _is_init = True
    asyncio.ensure_future(_ping_watch())
