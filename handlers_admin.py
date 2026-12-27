import asyncio
from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
import config as C, keys, storage, proxy
from harvest import harvest, ensure, validate_deep

router = Router()
E = C.EMOJI

def adm(fn):
    async def w(m: Message, *a, **k):
        if not storage.is_admin(m.from_user.id):
            return await m.answer(f'{E["lock"]} Admin only')
        return await fn(m, *a, **k)
    return w

def pick_uid(m, arg):
    if m.reply_to_message: return m.reply_to_message.from_user.id, None
    arg = (arg or "").strip()
    if not arg: return None, None
    if arg.lstrip("@").isdigit(): return int(arg.lstrip("@")), None
    return storage.resolve(arg), arg.lstrip("@").lower()

@router.message(Command("code"))
@adm
async def h_code(m: Message, cmd: CommandObject):
    arg = (cmd.args or "").strip()
    if not arg: return await m.answer(f'{E["gift"]} /code 24  or  /code @user')
    if not arg.lstrip("@").isdigit():
        uid = storage.resolve(arg)
        if not uid: return await m.answer(f'{E["no"]} User not found — must /start first')
        storage.UNLIMITED.add(uid)
        return await m.answer(f'{E["inf"]} @{arg.lstrip("@")} now unlimited')
    try: n = max(1, min(1000, int(arg)))
    except Exception: return await m.answer(f'{E["warn"]} /code 24')
    code = storage.new_code(n)
    await m.answer(f'{E["gift"]} Code created\n{E["credit"]} Value: {n}\n'
                   f'{E["redeem"]} <code>/redeem {code}</code>')

@router.message(Command("fill"))
@adm
async def h_fill(m: Message):
    x = await m.answer(f'{E["harvest"]} Harvesting fresh keys...')
    n = await harvest(90, deep=True)
    await x.edit_text(f'{E["ok"]} +{n} keys\n{E["key"]} Alive: {len(keys.alive())}/{storage.MIN_KEYS}')

@router.message(Command("reval"))
@adm
async def h_reval(m: Message):
    x = await m.answer(f'{E["check"]} Re-validating...')
    pool = [k for k in keys.KEYS if k["alive"]]
    res = await asyncio.gather(*(validate_deep(k["key"]) for k in pool)) if pool else []
    drop = 0
    for k, ok in zip(pool, res):
        if not ok: k["alive"] = False; drop += 1
    keys.prune()
    await x.edit_text(f'{E["check"]} {drop} dead removed\n{E["key"]} Alive: {len(keys.alive())}')

@router.message(Command("revoke"))
@adm
async def h_revoke(m: Message, cmd: CommandObject):
    arg = (cmd.args or "").strip()
    if arg:
        uid = int(arg) if arg.isdigit() else storage.resolve(arg)
        if not uid: return await m.answer(f'{E["no"]} User not found')
        for s in (storage.ALLOWED, storage.UNLIMITED, storage.BLOCKED):
            s.discard(uid)
        return await m.answer(f'{E["revoke"]} {uid} reset')
    x = await m.answer(f'{E["revoke"]} Flushing pool, keeping 1 best...')
    keys.wipe(keep=C.KEEP_KEYS)
    n = await harvest(130, deep=True)
    await x.edit_text(f'{E["fresh"]} Pool refreshed\n{E["harvest"]} +{n} new\n'
                      f'{E["key"]} Alive: {len(keys.alive())}/{storage.MIN_KEYS}')

@router.message(Command("proxy"))
@adm
async def h_proxy(m: Message):
    await m.answer(f'{E["proxy"]} Current: <code>{proxy.show()}</code>\n'
                   f'Pool: {len(proxy.POOL)} ({len(proxy.healthy())} healthy)\n'
                   f'{E["net"]} Strict mode — real IP hidden')

@router.message(Command("iprotate"))
@adm
async def h_iprotate(m: Message):
    x = await m.answer(f'{E["reload"]} Rotating IP...')
    n = await proxy.force_rotate()
    await x.edit_text(f'{E["net"]} Rotated\n{E["proxy"]} {proxy.show()}\n{E["ok"]} +{n} proxies')

@router.message(Command("min"))
@adm
async def h_min(m: Message, cmd: CommandObject):
    global MIN_KEYS
    try: storage.MIN_KEYS = max(3, min(200, int(cmd.args)))
    except Exception: return await m.answer(f'{E["warn"]} /min 25')
    await m.answer(f'{E["pool"]} Min: {storage.MIN_KEYS}')
    if len(keys.alive()) < storage.MIN_KEYS: asyncio.create_task(ensure(storage.MIN_KEYS))

@router.message(Command("amt"))
@adm
async def h_amt(m: Message, cmd: CommandObject):
    global KILL_AMOUNT
    try:
        a = round(float(cmd.args.replace("$","")) * 100); assert 50 <= a <= 50000
    except Exception: return await m.answer(f'{E["warn"]} /amt 1')
    C.KILL_AMOUNT = a
    await m.answer(f'{E["money"]} Kill amount: ${a/100:.2f}')

@router.message(Command("mode"))
@adm
async def h_mode(m: Message, cmd: CommandObject):
    v = (cmd.args or "").strip().lower()
    if v not in ("open","closed"): return await m.answer(f'{E["mode"]} /mode open | closed')
    storage.MODE = v
    await m.answer(f'{E["mode"]} Mode: <b>{v}</b>')

@router.message(Command("allow"))
@adm
async def h_allow(m: Message, cmd: CommandObject):
    uid, name = pick_uid(m, cmd.args)
    if not uid: return await m.answer(f'{E["warn"]} /allow @user | 123')
    storage.ALLOWED.add(uid); storage.BLOCKED.discard(uid)
    if name: storage.BLOCKED_NAMES.discard(name)
    await m.answer(f'{E["allow"]} {uid} allowed')

@router.message(Command("block"))
@adm
async def h_block(m: Message, cmd: CommandObject):
    uid, name = pick_uid(m, cmd.args)
    if not uid and not name: return await m.answer(f'{E["warn"]} /block @user | 123')
    if uid:
        storage.BLOCKED.add(uid)
        storage.UNLIMITED.discard(uid)
        storage.ALLOWED.discard(uid)
    if name: storage.BLOCKED_NAMES.add(name)
    await m.answer(f'{E["block"]} Blocked: {"@"+name if name else uid}')
    if uid:
        try: await m.bot.send_message(uid, f'{E["block"]} You are blocked')
        except Exception: pass

@router.message(Command("unblock"))
@adm
async def h_unblock(m: Message, cmd: CommandObject):
    uid, name = pick_uid(m, cmd.args)
    if uid: storage.BLOCKED.discard(uid)
    if name: storage.BLOCKED_NAMES.discard(name)
    await m.answer(f'{E["unblock"]} Unblocked: {"@"+name if name else uid}')

@router.message(Command("blocked"))
@adm
async def h_blocked(m: Message):
    if not storage.BLOCKED and not storage.BLOCKED_NAMES:
        return await m.answer(f'{E["ok"]} Nobody blocked')
    out = [f'{E["block"]} <b>Blocked</b>']
    for u in list(storage.BLOCKED)[:50]: out.append(f'• <code>{u}</code>')
    for n in list(storage.BLOCKED_NAMES)[:50]: out.append(f'• @{n}')
    await m.answer("\n".join(out))

@router.message(Command("credit"))
@adm
async def h_credit(m: Message, cmd: CommandObject):
    parts = (cmd.args or "").split()
    if len(parts) < 2: return await m.answer(f'{E["warn"]} /credit @user 100')
    uid = int(parts[0]) if parts[0].isdigit() else storage.resolve(parts[0])
    if not uid: return await m.answer(f'{E["no"]} User not found')
    try: n = int(parts[1])
    except Exception: return await m.answer(f'{E["warn"]} /credit @user 100')
    p = storage.prof(uid)
    p.credits = max(0, p.credits + n)
    await m.answer(f'{E["credit"]} {uid} → {p.credits}')

@router.message(Command("unlimited"))
@adm
async def h_unlimited(m: Message, cmd: CommandObject):
    uid, name = pick_uid(m, cmd.args)
    if not uid: return await m.answer(f'{E["warn"]} /unlimited @user')
    if uid in storage.UNLIMITED:
        storage.UNLIMITED.discard(uid)
        return await m.answer(f'{E["no"]} @{name or uid} normal again')
    storage.UNLIMITED.add(uid)
    await m.answer(f'{E["inf"]} @{name or uid} unlimited')

@router.message(Command("user"))
@adm
async def h_user(m: Message, cmd: CommandObject):
    uid, name = pick_uid(m, cmd.args)
    if not uid: return await m.answer(f'{E["warn"]} /user @name | 123')
    p = storage.PROFILES.get(uid)
    if not p: return await m.answer(f'{E["no"]} No data')
    tag = f'{E["inf"]} unlimited' if uid in storage.UNLIMITED else f'{E["credit"]} {p.credits}'
    await m.answer(f'{E["user"]} <code>{uid}</code> @{p.username or "—"}\n{tag}\n'
                   f'{E["memory"]} Killed: {len(p.killed)}\n'
                   f'{E["stats"]} Checked: {p.stats["checked"]}')

@router.message(Command("health"))
@adm
async def h_health(m: Message):
    await m.answer(f'{E["health"]} <b>OK</b>\n{E["proxy"]} {proxy.show()}\n'
                   f'{E["key"]} Pool: {len(keys.alive())}/{storage.MIN_KEYS}\n'
                   f'{E["net"]} Proxies: {len(proxy.healthy())}\n'
                   f'{E["user"]} Users: {len(storage.PROFILES)}\n{E["up"]} {storage.uptime()}')

@router.message(Command("broadcast"))
@adm
async def h_broadcast(m: Message, cmd: CommandObject):
    if not cmd.args: return await m.answer(f'{E["warn"]} /broadcast text')
    ok = bad = 0
    for uid in list(storage.PROFILES):
        try: await m.bot.send_message(uid, f'{E["broadcast"]} {cmd.args}'); ok += 1
        except Exception: bad += 1
        await asyncio.sleep(0.05)
    await m.answer(f'{E["ok"]} {ok} sent, {bad} failed')