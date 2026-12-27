import asyncio, logging
from aiohttp import web
import config as C, http_client

log = logging.getLogger("keepalive")

async def web_server():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="alive"))
    app.router.add_get("/health", lambda r: web.Response(text="ok"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", C.PORT).start()
    log.info("web :%d", C.PORT)

async def loop(bot):
    tick = 0
    while True:
        tick += 1
        try:
            if C.RENDER_URL:
                async with http_client._sess().get(C.RENDER_URL + "/health", timeout=12) as r:
                    log.info("self-ping %d", r.status)
        except Exception as e:
            log.warning("self-ping: %s", e)
        if tick % 3 == 0:
            try:
                await bot.get_me()
                log.info("tg-ping ok")
            except Exception as e:
                log.warning("tg-ping: %s", e)
        await asyncio.sleep(C.KEEPALIVE)