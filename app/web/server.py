"""Mini ilova serveri: statik sahifa va JSON API (Telegram initData bilan himoyalangan)."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from pathlib import Path
from urllib.parse import parse_qsl

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiohttp import web

from .. import db
from .. import texts as T
from ..config import BOT_TOKEN, CLAN_PRICE, DEV_MODE, SHOP, TUTORIAL_BONUS, WEBAPP_URL, Runtime
from ..game.engine import esc
from ..game.manager import M, Party
from ..game.roles import ROLES, TEAM_NAMES, TOGGLE_ROLES, cycle_role, role_min_players
from ..handlers.payments import PACKS, invoice_args
from ..handlers.user import ACTIVE_ROLE_PRICE, CHEST_PRICE, EXCHANGE_RATE, give_bonus, open_chest

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"


# ======================================================================= auth
def check_init_data(init_data: str) -> dict | None:
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received = pairs.pop("hash", "")
        check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, received):
            return None
        if time.time() - int(pairs.get("auth_date", "0")) > 86400 * 2:
            return None
        return json.loads(pairs.get("user", "{}"))
    except Exception:  # noqa: BLE001
        return None


async def auth(request: web.Request) -> tuple[dict, dict]:
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = {}
    user = check_init_data(body.get("initData") or request.headers.get("X-Init-Data", ""))
    if not user and DEV_MODE and body.get("dev_uid"):
        uid = int(body["dev_uid"])
        user = {"id": uid, "first_name": body.get("dev_name") or f"Test{uid}"}
    if not user or "id" not in user:
        raise web.HTTPUnauthorized(text=json.dumps({"ok": False, "error": "Telegram orqali oching"}),
                                   content_type="application/json")
    name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x) or "O'yinchi"
    user["name"] = name[:40]
    u, _ = await db.ensure_user(user["id"], name, user.get("username"))
    if u.banned:
        raise web.HTTPForbidden()
    return user, body


def ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def err(msg: str) -> web.Response:
    return web.json_response({"ok": False, "error": msg})


# ======================================================================= ma'lumotlar
async def profile_dict(uid: int) -> dict:
    u = await db.get_user(uid)
    clan = await db.get_clan(u.clan_id) if u.clan_id else None
    party = M.party_of(uid)
    return {
        "id": u.id, "name": u.name, "money": u.money, "diamonds": u.diamonds, "rating": u.rating,
        "games": u.games, "wins": u.wins, "shield": u.shield, "docs": u.docs, "title": T.title_for(u.rating),
        "rank": await db.user_rank(uid), "tutorial_done": u.tutorial_done, "hints": u.hints,
        "active_role": u.active_role,
        "clan": {"id": clan.id, "name": clan.name, "emoji": clan.emoji, "points": clan.points,
                 "owner": clan.owner_id == uid} if clan else None,
        "party": party.summary() if party else None,
        "party_link": f"https://t.me/{Runtime.bot_username}?start=party_{party.id}" if party else None,
    }


def roles_list() -> list[dict]:
    need = role_min_players()
    return [{"key": r.key, "name": r.name, "emoji": r.emoji, "team": r.team, "team_name": TEAM_NAMES[r.team],
             "desc": r.desc, "tip": r.tip, "from": need.get(r.key, 4)} for r in ROLES.values()]


def room_dict(uid: int) -> dict | None:
    r = M.room_of(uid)
    if not r:
        return None
    d = r.summary()
    d.update({"code": r.code, "owner": r.owner, "is_owner": r.owner == uid,
              "players": r.players, "chat": r.chat[-60:],
              "roles_off": sorted(r.off), "roles_add": sorted(r.add),
              "link": f"https://t.me/{Runtime.bot_username}?start=room_{r.code}"})
    return d


def state_dict(uid: int) -> dict:
    g = M.game_of(uid)
    r = M.room_of(uid)
    if not g and r and r.game:  # tugagan o'yin natijasini ko'rsatish
        g = r.game
    game = g.view(uid) if g else None
    if game and g.mode == "group":
        game["title"] = g.title
    return {"room": room_dict(uid), "game": game, "party": M.party_of(uid).summary() if M.party_of(uid) else None}


# ======================================================================= handlerlar
async def index(request: web.Request):
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def api_init(request: web.Request):
    user, _ = await auth(request)
    return ok(me=await profile_dict(user["id"]), roles=roles_list(),
              shop=[{"key": k, "name": n, "emoji": e, "desc": d, "price": p, "dprice": dp} for k, (n, e, d, p, dp) in SHOP.items()],
              chest_price=CHEST_PRICE, exchange_rate=EXCHANGE_RATE, active_role_price=list(ACTIVE_ROLE_PRICE), packs=[{"d": d, "stars": s} for d, s in PACKS.items()],
              clan_price=CLAN_PRICE, tutorial=[{"title": t, "body": b} for t, b in T.TUTORIAL],
              quiz=[{"q": q, "opts": o, "right": r} for q, o, r in T.QUIZ], tutorial_bonus=TUTORIAL_BONUS,
              bot=Runtime.bot_username, **state_dict(user["id"]))


async def api_me(request: web.Request):
    user, _ = await auth(request)
    return ok(me=await profile_dict(user["id"]))


async def api_state(request: web.Request):
    user, _ = await auth(request)
    return ok(**state_dict(user["id"]))


async def api_rooms(request: web.Request):
    await auth(request)
    return ok(rooms=M.public_rooms())


async def api_room(request: web.Request):
    user, b = await auth(request)
    uid, name, act = user["id"], user["name"], b.get("action")
    if act == "create":
        if M.game_of(uid):
            return err("Siz hozir o'yindasiz")
        M.create_room(uid, name, (b.get("name") or "").strip()[:30], bool(b.get("public", True)),
                      int(b.get("max", 10)), team=bool(b.get("team")))
        r = M.room_of(uid)
        if r.team:  # jamoadoshlarni ham xonaga taklif qilish uchun havola ko'rsatiladi
            M.room_chat(r, 0, "", "🤝 Jamoaviy xona: bir partydagi do'stlar bir tomonda o'ynaydi.")
    elif act == "join":
        r = M.find_room(b.get("code", ""))
        if not r:
            return err("Xona topilmadi")
        good, msg = M.join_room(uid, name, r)
        if not good:
            return err(msg)
    elif act == "leave":
        M.leave_room(uid)
    elif act == "chat":
        r = M.room_of(uid)
        text = (b.get("text") or "").strip()
        if r and text:
            if r.game and not r.game.over and r.game.get(uid):
                good, msg = await r.game.post_chat(uid, text, b.get("channel"))
                if not good:
                    return err(msg)
            else:
                M.room_chat(r, uid, name, text)
    elif act in ("bots", "kick_bots", "start", "settings"):
        r = M.room_of(uid)
        if not r or r.owner != uid:
            return err("Faqat xona egasi")
        if act == "bots":
            M.add_bots(r, int(b.get("count", 1)))
        elif act == "kick_bots":
            M.kick_bots(r)
        elif act == "settings":
            if "team" in b:
                r.team = bool(b["team"])
            if "public" in b:
                r.public = bool(b["public"])
            if "max" in b:
                r.max = max(4, min(30, int(b["max"])))
                if r.max < len(r.players):  # avval ortiqcha botlar chiqariladi
                    extra = len(r.players) - r.max
                    for p in [p for p in reversed(r.players) if p["ai"]][:extra]:
                        r.players.remove(p)
                    r.max = max(r.max, len(r.players))
            if b.get("role") in TOGGLE_ROLES:
                r.off, r.add, _ = cycle_role(b["role"], r.off, r.add)
            if b.get("roles") == "auto":
                r.off, r.add = set(), set()
            elif b.get("roles") == "all":
                r.off, r.add = set(), set(TOGGLE_ROLES)
        else:
            good, msg = await M.start_room(r)
            if not good:
                return err(msg)
    elif act == "practice":
        if M.game_of(uid):
            return err("Siz hozir o'yindasiz")
        await M.practice(uid, name, max(5, min(12, int(b.get("size", 8)))))
    else:
        return err("Noma'lum amal")
    return ok(**state_dict(uid))


async def api_game(request: web.Request):
    user, b = await auth(request)
    uid = user["id"]
    g = M.game_of(uid)
    if not g:
        return err("Siz hozir o'yinda emassiz")
    act = b.get("action")
    if act == "night":
        good, msg = await g.submit_action(uid, b.get("kind", ""), int(b.get("target", 0)))
    elif act == "vote":
        good, msg = await g.submit_vote(uid, int(b.get("target", 0)))
    elif act == "confirm":
        good, msg = await g.submit_confirm(uid, bool(b.get("yes")))
    elif act == "chat":
        if g.mode == "group" and uid not in g.last_words and b.get("channel") not in ("mafia", "party"):
            return err("Guruh o'yinida muhokama guruhning o'zida bo'ladi")
        good, msg = await g.post_chat(uid, b.get("text", ""), b.get("channel"))
    elif act == "leave":
        if g.mode == "group":
            return err("Guruh o'yinidan guruhda /leave bilan chiqing")
        M.leave_room(uid)
        good, msg = True, "Chiqdingiz"
    else:
        return err("Noma'lum amal")
    if not good:
        return err(msg)
    return ok(msg=msg, **state_dict(uid))


async def api_shop(request: web.Request):
    user, b = await auth(request)
    uid, act = user["id"], b.get("action")
    msg = ""
    if act == "buy":
        key, cur = b.get("key"), b.get("cur", "m")
        if key not in SHOP:
            return err("Bunday buyum yo'q")
        n, e, _d, price, dprice = SHOP[key]
        if not await db.spend(uid, money=price if cur == "m" else 0, diamonds=dprice if cur == "d" else 0, **{key: 1}):
            return err("Mablag' yetarli emas")
        msg = f"{e} {n} sotib olindi!"
    elif act == "chest":
        good, msg = await open_chest(uid)
        if not good:
            return err(msg)
    elif act == "exchange":
        if not await db.spend(uid, diamonds=1, money=-EXCHANGE_RATE):
            return err("Olmos yetarli emas")
        msg = f"+{EXCHANGE_RATE}$"
    elif act == "bonus":
        msg = await give_bonus(uid)
    elif act == "active_role":
        from ..game.roles import PICKABLE_ROLES
        role, cur = b.get("role"), b.get("cur", "m")
        if role not in PICKABLE_ROLES:
            return err("Bunday rol yo'q")
        if not await db.spend(uid, money=ACTIVE_ROLE_PRICE[0] if cur == "m" else 0,
                              diamonds=ACTIVE_ROLE_PRICE[1] if cur == "d" else 0):
            return err("Mablag' yetarli emas")
        await db.set_user(uid, active_role=role)
        msg = f"🎭 Aktiv rol: {ROLES[role].emoji} {ROLES[role].name}"
    elif act == "stars":
        d = int(b.get("d", 0))
        if d not in PACKS:
            return err("Noto'g'ri paket")
        bot: Bot = request.app["bot"]
        link = await bot.create_invoice_link(**invoice_args(d))
        return ok(link=link)
    else:
        return err("Noma'lum amal")
    return ok(msg=msg, me=await profile_dict(uid))


async def api_top(request: web.Request):
    user, _ = await auth(request)
    users = await db.top_users(30)
    return ok(users=[{"id": u.id, "name": u.name, "rating": u.rating, "wins": u.wins, "games": u.games,
                      "title": T.title_for(u.rating)} for u in users],
              clans=await db.list_clans(20), my_rank=await db.user_rank(user["id"]))


async def api_party(request: web.Request):
    user, b = await auth(request)
    uid, act = user["id"], b.get("action")
    if act == "create":
        M.create_party(uid, user["name"])
    elif act == "join":
        good, msg, _p = M.join_party(uid, user["name"], b.get("code", ""))
        if not good:
            return err(msg)
    elif act == "leave":
        M.leave_party(uid)
    elif act == "play":
        p = M.party_of(uid)
        if not p:
            return err("Avval jamoa tuzing")
        if M.game_of(uid):
            return err("Siz hozir o'yindasiz")
        r = M.create_room(uid, user["name"], f"{user['name'][:20]} jamoasi", bool(b.get("public", False)), 30, team=True)
        joined, busy = [], []
        for mid, mname in list(p.members.items()):
            if mid == uid:
                continue
            good, _m = M.join_room(mid, mname, r)
            (joined if good else busy).append((mid, mname))
        M.room_chat(r, 0, "", f"🤝 Jamoa xonasi ochildi. Jamoa doim bir tomonda o'ynaydi. "
                              f"O'yin uchun kamida 4 kishi kerak — do'stlarni taklif qiling yoki bot qo'shing.")
        bot = request.app.get("bot")
        if bot and WEBAPP_URL:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text="🎮 Xonaga kirish", web_app=WebAppInfo(url=WEBAPP_URL))]])
            for mid, _n in joined + busy:
                try:
                    await bot.send_message(mid, f"🤝 <b>{esc(user['name'])}</b> jamoa xonasini ochdi! "
                                                f"Kod: <code>{r.code}</code>\nKirib o'yinga tayyorlaning 👇", reply_markup=kb)
                except Exception:  # bot bloklangan yoki hali /start bosilmagan
                    pass
        return ok(me=await profile_dict(uid), **state_dict(uid))
    return ok(me=await profile_dict(uid))


async def api_clan(request: web.Request):
    user, b = await auth(request)
    uid, act = user["id"], b.get("action")
    u = await db.get_user(uid)
    if act == "create":
        name = (b.get("name") or "").strip()
        emoji = (b.get("emoji") or "🛡")[:2]
        if u.clan_id:
            return err("Siz allaqachon klandasiz")
        if not 3 <= len(name) <= 20:
            return err("Nom 3–20 belgi bo'lsin")
        if not await db.spend(uid, money=CLAN_PRICE):
            return err(f"Klan uchun {CLAN_PRICE}$ kerak")
        if not await db.create_clan(uid, name, emoji):
            await db.add_user(uid, money=CLAN_PRICE)
            return err("Bunday nomli klan bor")
    elif act == "join":
        if u.clan_id:
            return err("Avval hozirgi klandan chiqing")
        cid = int(b.get("id", 0))
        if not await db.get_clan(cid) or len(await db.clan_members(cid)) >= 20:
            return err("Klan topilmadi yoki to'la")
        await db.set_user(uid, clan_id=cid)
    elif act == "leave":
        clan = await db.get_clan(u.clan_id) if u.clan_id else None
        if clan and clan.owner_id == uid:
            await db.delete_clan(clan.id)
        else:
            await db.set_user(uid, clan_id=None)
    elif act == "info":
        if not u.clan_id:
            return ok(members=[], clans=await db.list_clans(20))
        members = await db.clan_members(u.clan_id)
        return ok(members=[{"name": x.name, "rating": x.rating, "id": x.id} for x in members])
    return ok(me=await profile_dict(uid))


async def api_tutorial(request: web.Request):
    user, b = await auth(request)
    uid = user["id"]
    u = await db.get_user(uid)
    bonus = 0
    if b.get("completed") and not u.tutorial_done:
        bonus = TUTORIAL_BONUS
        await db.add_user(uid, money=bonus)
    await db.set_user(uid, tutorial_done=True)
    return ok(bonus=bonus, me=await profile_dict(uid))


def build_app(bot: Bot) -> web.Application:
    app = web.Application()
    app["bot"] = bot
    app.router.add_get("/", index)
    app.router.add_get("/health", lambda r: web.Response(text="ok"))
    app.router.add_static("/static", STATIC)
    for path, fn in {"init": api_init, "me": api_me, "state": api_state, "rooms": api_rooms, "room": api_room,
                     "game": api_game, "shop": api_shop, "top": api_top, "party": api_party, "clan": api_clan,
                     "tutorial": api_tutorial}.items():
        app.router.add_post(f"/api/{path}", fn)
    return app
