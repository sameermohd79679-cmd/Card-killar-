import asyncio, logging, time
import config as C, storage

log = logging.getLogger("weekly")
E = C.EMOJI

async def loop(bot):
    while True:
        try:
            t = time.gmtime()
            today = time.strftime("%Y-%m-%d", t)
            if t.tm_wday == 6:
                for p in list(storage.PROFILES.values()):
                    if p.weekly == today: continue
                    p.credits += C.WEEKLY_BONUS
                    p.weekly = today
                    try:
                        await bot.send_message(
                            p.uid, f'{E["gift"]} Weekly bonus\n'
                                   f'{E["credit"]} +{C.WEEKLY_BONUS} credits\n'
                                   f'{E["money"]} Balance: {p.credits}')
                    except Exception: pass
                    await asyncio.sleep(0.05)
                log.info("weekly bonus done")
        except Exception as e:
            log.warning("weekly: %s", e)
        await asyncio.sleep(1800)