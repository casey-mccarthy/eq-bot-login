# webserver.py: tiny aiohttp server that serves the live EQ window screenshot.
#
# Runs a background task that captures the EQ window every SCREENSHOT_INTERVAL
# seconds and caches the PNG bytes in memory. The UI is just an <img> on a JS
# refresh loop. All routes require WEB_AUTH_TOKEN, supplied either via
# Authorization: Bearer <token> or ?token=<token>.

import asyncio
import logging
import time

import cv2
from aiohttp import web

import conf
import eqcmd
import relogger

_LOGGER = logging.getLogger("webserver")

_latest_png = None
_latest_capture_ts = 0.0
_last_log_line = ""
_started_at = time.time()


def _attach_log_listener():
    import eqlog

    async def _watch():
        global _last_log_line
        with eqlog.tap() as tap:
            while True:
                _last_log_line = await tap.next_line()

    asyncio.ensure_future(_watch())


async def _capture_loop():
    global _latest_png, _latest_capture_ts
    interval = getattr(conf, "SCREENSHOT_INTERVAL", 3)
    while True:
        try:
            img = await asyncio.get_event_loop().run_in_executor(None, relogger._capture)
            ok, buf = cv2.imencode(".png", img)
            if ok:
                _latest_png = bytes(buf)
                _latest_capture_ts = time.time()
        except Exception as exc:
            _LOGGER.debug("Screenshot capture failed: %s", exc)
        await asyncio.sleep(interval)


def _authorized(request: web.Request) -> bool:
    expected = getattr(conf, "WEB_AUTH_TOKEN", "")
    if not expected:
        return False
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer ") and auth[len("Bearer "):] == expected:
        return True
    return request.query.get("token") == expected


_INDEX_HTML = """<!doctype html>
<html><head><title>EQ Box</title>
<style>
body{margin:0;background:#111;color:#ddd;font-family:monospace;}
#bar{padding:6px 10px;font-size:12px;}
img{display:block;max-width:100%;height:auto;}
</style></head>
<body>
<div id="bar">ready=<span id="r">?</span> | last=<span id="l">-</span> | uptime=<span id="u">-</span>s</div>
<img id="shot" src="/screenshot.png?token={token}">
<script>
const token = {token_js};
function refresh(){{
  document.getElementById('shot').src = '/screenshot.png?token=' + encodeURIComponent(token) + '&t=' + Date.now();
  fetch('/status?token=' + encodeURIComponent(token)).then(r => r.json()).then(s => {{
    document.getElementById('r').textContent = s.ready;
    document.getElementById('l').textContent = s.last_line || '-';
    document.getElementById('u').textContent = s.uptime_s;
  }}).catch(() => {{}});
}}
setInterval(refresh, {interval_ms});
</script></body></html>
"""


async def _index(request):
    if not _authorized(request):
        return web.Response(status=401, text="unauthorized")
    import json
    token = conf.WEB_AUTH_TOKEN
    interval_ms = int(getattr(conf, "SCREENSHOT_INTERVAL", 3) * 1000)
    body = _INDEX_HTML.format(
        token=token,
        token_js=json.dumps(token),
        interval_ms=interval_ms,
    )
    return web.Response(text=body, content_type="text/html")


async def _screenshot(request):
    if not _authorized(request):
        return web.Response(status=401, text="unauthorized")
    if _latest_png is None:
        return web.Response(status=503, text="no screenshot yet")
    return web.Response(body=_latest_png, content_type="image/png")


async def _status(request):
    if not _authorized(request):
        return web.Response(status=401, text="unauthorized")
    return web.json_response({
        "ready": eqcmd.is_ready(),
        "last_line": _last_log_line,
        "uptime_s": int(time.time() - _started_at),
        "last_capture_age_s": int(time.time() - _latest_capture_ts) if _latest_capture_ts else None,
    })


_is_init = False


async def init():
    global _is_init
    if _is_init:
        return
    _is_init = True

    app = web.Application()
    app.router.add_get("/", _index)
    app.router.add_get("/screenshot.png", _screenshot)
    app.router.add_get("/status", _status)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, conf.WEB_HOST, conf.WEB_PORT)
    await site.start()
    _LOGGER.info("Webserver listening on %s:%s", conf.WEB_HOST, conf.WEB_PORT)

    asyncio.ensure_future(_capture_loop())
    _attach_log_listener()
