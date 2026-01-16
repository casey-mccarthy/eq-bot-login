# misc.py: Utility functions
# Extracted from https://github.com/GontikR99/r99info

import asyncio
import logging

_LOGGER = logging.getLogger("misc")


def timeout(duration):
    """Decorator to add a strict timeout to a coroutine"""
    def rewrite(fn):
        async def wrapper1(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except asyncio.CancelledError:
                pass

        async def wrapper2(*args, **kwargs):
            fut = asyncio.ensure_future(wrapper1(*args, **kwargs))
            try:
                return await asyncio.wait_for(fut, timeout=duration)
            except asyncio.TimeoutError:
                return None
        return wrapper2
    return rewrite


def trimiso(dt):
    """Trim ISO datetime string to remove fractional seconds"""
    if "." in dt:
        dt = dt[:dt.find(".")]
    dt = dt.replace("T", " ")
    return dt


def inicap(text):
    """Capitalize first letter, lowercase rest"""
    if len(text) == 0:
        return ""
    return text.upper()[0] + text.lower()[1:]
