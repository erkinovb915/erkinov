"""Guruhdagi o'yin: ro'yxat, boshlash, to'xtatish, sozlamalar, jimlik."""
from __future__ import annotations

import asyncio
import logging
import time

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import ChatMemberUpdatedFilter, Command, CommandStart, IS_MEMBER, IS_NOT_MEMBER
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message, User

from .. import db
from .. import keyboards as K
from ..config import ADMIN_IDS
from ..game.engine import Game, GameSettings, esc
from ..game.manager import M
from ..transport import TelegramTransport

log = logging.getLogger(__name__)
router = Router()
router.message.filter(F.chat.type.in_({"group", "supergroup"}))

EXTEND = 30


async def is_admin(bot: Bot, chat_id: int, uid: int) -> bool:
    if uid in ADMIN_IDS:
        return True
    try:
        m = await bot.get_chat_member(chat_id, uid)
        return m.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
    except TelegramBadRequest:
        return False


def reg_text(g: Game) -> str:
    left = max(0, int(g.reg_deadline - time.time()))
    names = "\n".join(f"{i}. {p.link}" for i, p in enumerate(g.players.values(), 1)) or "— hali hech kim yo'q —"
    mode = ("\n🤝 <b>Jamoaviy rejim yoqilgan:</b> /party orqali tuzilgan do'stlar bir tomonda o'ynaydi."
            if g.team_mode else "")
    return (f"🎲 <b>Mafia — ro'yxatdan o'tish!</b>\n"
            f"⏳ Qoldi: ~{left} soniya   👥 {len(g.players)}/{g.s.max_players} (kamida {g.s.min_players})\n"
            f"{mode}\n\n<b>O'yinchilar:</b>\n{names}\n\n"
            "👇 Qo'shilish uchun tugmani bosing — bot ochiladi va siz ro'yxatga tushasiz.\n"
            "🆕 Birinchi marta o'ynayotgan bo'lsangiz, bot sizga hammasini tushuntiradi.")


async def drop_reg(bot: Bot, g: Game):
    """Ro'yxat xabarini qadashdan olib, o'chiradi (o'yin bekor bo'lsa yoki to'xtatilsa)."""
    if not g.reg_msg_id:
        return
    try:
        await bot.unpin_chat_message(g.chat_id, message_id=g.reg_msg_id)
    except TelegramBadRequest:
        pass
    try:
        await bot.delete_message(g.chat_id, g.reg_msg_id)
    except TelegramBadRequest:
        pass
    g.reg_msg_id = None


async def update_reg(bot: Bot, g: Game):
    if not g.reg_msg_id:
        return
    try:
        await bot.edit_message_text(reg_text(g), chat_id=g.chat_id, message_id=g.reg_msg_id,
                                    reply_markup=K.join_kb(g.chat_id), disable_web_page_preview=True)
    except TelegramBadRequest:
        pass


async def start_group_game(bot: Bot, g: Game):
    if g.phase != "lobby" or g.task:
        return
    if g.reg_task and not g.reg_task.done() and g.reg_task is not asyncio.current_task():
        g.reg_task.cancel()
    if g.reg_msg_id:  # Aces kabi: ro'yxat xabari o'chadi, o'rniga "O'yin boshlandi" chiqadi
        try:
            await bot.unpin_chat_message(g.chat_id, message_id=g.reg_msg_id)
        except TelegramBadRequest:
            pass
        try:
            await bot.delete_message(g.chat_id, g.reg_msg_id)
        except TelegramBadRequest:
            try:
                await bot.edit_message_text(f"✅ Ro'yxat yopildi. O'yinchilar: {len(g.players)}",
                                            chat_id=g.chat_id, message_id=g.reg_msg_id)
            except TelegramBadRequest:
                pass
    M.bind(g)
    await M.prepare_players(g)
    g.start()


async def reg_countdown(bot: Bot, g: Game):
    try:
        warned = False
        while g.phase == "lobby" and not g.stopped:
            left = g.reg_deadline - time.time()
            if left <= 0:
                break
            if left <= 30 and not warned and len(g.players) < g.s.min_players:
                warned = True
                await bot.send_message(g.chat_id, f"⏳ 30 soniya qoldi! Yana {g.s.min_players - len(g.players)} "
                                                  "o'yinchi kerak.", reply_markup=K.join_kb(g.chat_id))
            await asyncio.sleep(min(left, 15))
            await update_reg(bot, g)
        if g.phase != "lobby" or g.stopped:
            return
        if len(g.players) >= g.s.min_players:
            await start_group_game(bot, g)
        else:
            await bot.send_message(g.chat_id, f"😕 O'yinchilar yetarli emas ({len(g.players)}/{g.s.min_players}). "
                                              "O'yin bekor qilindi. Qayta boshlash: /game")
            await drop_reg(bot, g)
            g.stop()
            M.forget(g)
    except asyncio.CancelledError:
        pass
    except Exception:  # noqa: BLE001
        log.exception("ro'yxat")


async def join_group_game(bot: Bot, user: User, chat_id: int) -> tuple[bool, str]:
    g = M.by_chat.get(chat_id)
    if not g or g.over:
        return False, "❌ Bu guruhda hozir ro'yxat ochiq emas."
    if user.id in g.players:
        return True, f"✅ Siz allaqachon «{esc(g.title)}» o'yinidasiz. O'yin boshlanishini kuting."
    if g.phase != "lobby":
        return False, "⏳ O'yin allaqachon boshlangan. Keyingisiga qo'shilasiz!"
    other = M.game_of(user.id)
    if other and other is not g:
        return False, "❌ Siz boshqa o'yindasiz. Avval uni tugating."
    room = M.room_of(user.id)
    if room and room.status == "playing":
        return False, "❌ Siz mini ilovadagi o'yindasiz."
    if not g.add_player(user.id, user.full_name):
        return False, "❌ Ro'yxat to'lgan."
    M.user_game[user.id] = g.id
    await update_reg(bot, g)
    if len(g.players) >= g.s.max_players:
        await start_group_game(bot, g)
    party = M.party_of(user.id)
    extra = ""
    if g.team_mode and party:
        inside = [n for u, n in party.members.items() if u in g.players and u != user.id]
        extra = ("\n🤝 Jamoangizdan o'yinda: " + ", ".join(esc(n) for n in inside)) if inside else \
            "\n🤝 Jamoadoshlaringizni ham chaqiring — shunda bir tomonda o'ynaysiz."
    return True, f"✅ Siz «{esc(g.title)}» guruhidagi o'yinga qo'shildingiz!{extra}\n\nRolingizni shu yerda olasiz. 🤫"


# ======================================================================= buyruqlar
@router.message(Command("game"))
async def cmd_game(m: Message, bot: Bot):
    g = M.by_chat.get(m.chat.id)
    if g and not g.over:
        if g.phase == "lobby":
            await m.answer("📋 Ro'yxat allaqachon ochiq 👇", reply_markup=K.join_kb(m.chat.id))
        else:
            await m.answer("🎭 O'yin ketyapti. Tugashini kuting.")
        return
    grp = await db.ensure_group(m.chat.id, m.chat.title or "")
    st = GameSettings(reg=grp.reg_time, night=grp.night_time, day=grp.day_time, vote=grp.vote_time,
                      items=grp.items, silence=grp.silence, min_players=grp.min_players,
                      disabled=frozenset(r for r in (grp.disabled_roles or "").split(",") if r))
    g = Game("group", st, TelegramTransport(bot), chat_id=m.chat.id, title=m.chat.title or "Guruh")
    g.team_mode = grp.team_mode
    g.starter_id = m.from_user.id
    g.reg_deadline = time.time() + st.reg
    M.register(g)
    M.by_chat[m.chat.id] = g
    msg = await m.answer(reg_text(g), reply_markup=K.join_kb(m.chat.id), disable_web_page_preview=True)
    g.reg_msg_id = msg.message_id
    try:
        await bot.pin_chat_message(m.chat.id, msg.message_id, disable_notification=True)
    except TelegramBadRequest:
        pass
    g.reg_task = asyncio.create_task(reg_countdown(bot, g))


@router.message(CommandStart())
async def cmd_force_start(m: Message, bot: Bot):
    g = M.by_chat.get(m.chat.id)
    if not g or g.phase != "lobby":
        await m.answer("Avval /game bilan ro'yxat oching.")
        return
    if m.from_user.id != g.starter_id and not await is_admin(bot, m.chat.id, m.from_user.id):
        await m.answer("Faqat adminlar yoki ro'yxatni ochgan odam darhol boshlay oladi.")
        return
    if len(g.players) < g.s.min_players:
        await m.answer(f"Kamida {g.s.min_players} o'yinchi kerak. Hozir: {len(g.players)}")
        return
    await start_group_game(bot, g)


@router.message(Command("extend"))
async def cmd_extend(m: Message, bot: Bot):
    g = M.by_chat.get(m.chat.id)
    if not g or g.phase != "lobby":
        return
    g.reg_deadline += EXTEND
    await m.answer(f"⏳ Ro'yxat {EXTEND} soniyaga uzaytirildi.", reply_markup=K.join_kb(m.chat.id))
    await update_reg(bot, g)


@router.message(Command("leave"))
async def cmd_leave(m: Message, bot: Bot):
    g = M.by_chat.get(m.chat.id)
    if not g or m.from_user.id not in g.players:
        return
    lobby = g.phase == "lobby"
    g.leave(m.from_user.id)
    if lobby:
        M.user_game.pop(m.from_user.id, None)
        await update_reg(bot, g)
        await m.reply("🚪 Ro'yxatdan chiqdingiz.")


@router.message(Command("stop"))
async def cmd_stop(m: Message, bot: Bot):
    g = M.by_chat.get(m.chat.id)
    if not g:
        return
    if not await is_admin(bot, m.chat.id, m.from_user.id):
        await m.answer("Faqat adminlar to'xtata oladi.")
        return
    if g.phase == "lobby":
        await drop_reg(bot, g)
    g.stop()
    M.forget(g)
    await m.answer("⛔️ O'yin to'xtatildi.")


CALL_COOLDOWN = 300
DEFAULT_NAME = "do'st"
_last_call: dict[int, float] = {}


@router.message(Command("chaqir", "call"))
async def cmd_call(m: Message, bot: Bot):
    """Guruhda yozgan a'zolarni o'yinga chaqirish (adminlar yoki ro'yxatni ochgan odam)."""
    g = M.by_chat.get(m.chat.id)
    if not await is_admin(bot, m.chat.id, m.from_user.id) and not (g and g.starter_id == m.from_user.id):
        await m.answer("Chaqirish faqat adminlar uchun.")
        return
    left = CALL_COOLDOWN - (time.time() - _last_call.get(m.chat.id, 0))
    if left > 0:
        await m.answer(f"⏳ Yana {int(left // 60) + 1} daqiqadan keyin chaqirish mumkin.")
        return
    _last_call[m.chat.id] = time.time()
    members = [x for x in await db.group_members(m.chat.id) if x.user_id != m.from_user.id]
    if g:
        members = [x for x in members if x.user_id not in g.players]
    if not members:
        await m.answer("Hali chaqiradigan a'zolar yo'q. Bot guruhda yozganlarni eslab qoladi.")
        return
    kb = K.join_kb(m.chat.id) if g and g.phase == "lobby" else None
    head = "📢 <b>Mafia o'yiniga taklif!</b> Keling, o'ynaymiz:" if kb else "📢 <b>Mafia o'ynaymizmi?</b> Keling:"
    for i in range(0, min(len(members), 100), 5):
        chunk = members[i:i + 5]
        tags = " ".join(f'<a href="tg://user?id={x.user_id}">{esc(x.name or DEFAULT_NAME)}</a>' for x in chunk)
        try:
            await bot.send_message(m.chat.id, f"{head}\n{tags}", reply_markup=kb)
        except TelegramBadRequest:
            break
        await asyncio.sleep(1.2)


@router.message(Command("top"))
async def cmd_top_group(m: Message):
    from .user import top_text
    await m.answer(await top_text())


@router.message(Command("rules", "help"))
async def cmd_rules_group(m: Message):
    from .. import texts as T
    await m.answer(T.RULES + "\n\n" + T.COMMANDS_HELP)


@router.message(Command("settings"))
async def cmd_settings(m: Message, bot: Bot):
    if not await is_admin(bot, m.chat.id, m.from_user.id):
        await m.answer("Sozlamalar faqat adminlar uchun.")
        return
    grp = await db.ensure_group(m.chat.id, m.chat.title or "")
    await m.answer("⚙️ <b>Guruh sozlamalari</b>\nQiymatni o'zgartirish uchun bosing:", reply_markup=K.settings_kb(grp))


@router.callback_query(F.data.startswith("gs:"))
async def settings_cb(c: CallbackQuery, bot: Bot):
    field = c.data.split(":")[1]
    chat_id = c.message.chat.id
    if not await is_admin(bot, chat_id, c.from_user.id):
        await c.answer("Faqat adminlar uchun", show_alert=True)
        return
    if field == "close":
        await c.message.delete()
        return
    if field == "roles":
        grp = await db.ensure_group(chat_id)
        await c.message.edit_text(
            "🎭 <b>O'yindagi rollar</b>\nBosib yoqing yoki o'chiring. Qavsda — rol nechta o'yinchidan boshlab qo'shilishi.\n"
            "O'chirilgan mafiya roli oddiy Mafiyaga, boshqalari Tinch aholiga almashadi.\n"
            "Don, Mafiya va Tinch aholi doim bo'ladi.", reply_markup=K.roles_toggle_kb(grp))
        await c.answer()
        return
    if field == "back":
        grp = await db.ensure_group(chat_id)
        await c.message.edit_text("⚙️ <b>Guruh sozlamalari</b>\nQiymatni o'zgartirish uchun bosing:",
                                  reply_markup=K.settings_kb(grp))
        await c.answer()
        return
    if field not in K.SETTINGS_FIELDS:
        await c.answer()
        return
    grp = await db.ensure_group(chat_id)
    opts = K.SETTINGS_FIELDS[field][1]
    cur = getattr(grp, field)
    nxt = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
    await db.set_group(chat_id, **{field: nxt})
    grp = await db.ensure_group(chat_id)
    await c.message.edit_reply_markup(reply_markup=K.settings_kb(grp))
    await c.answer("Keyingi o'yindan kuchga kiradi")


@router.callback_query(F.data.startswith("gr:"))
async def roles_toggle_cb(c: CallbackQuery, bot: Bot):
    from ..game.roles import ROLES, TOGGLE_ROLES
    key = c.data.split(":", 1)[1]
    chat_id = c.message.chat.id
    if not await is_admin(bot, chat_id, c.from_user.id):
        await c.answer("Faqat adminlar uchun", show_alert=True)
        return
    grp = await db.ensure_group(chat_id)
    off = set(r for r in (grp.disabled_roles or "").split(",") if r)
    if key == "__all":
        off = set()
        msg = "Hamma rollar yoqildi"
    elif key in TOGGLE_ROLES:
        if key in off:
            off.discard(key)
            msg = f"{ROLES[key].emoji} {ROLES[key].name} yoqildi"
        else:
            off.add(key)
            msg = f"{ROLES[key].emoji} {ROLES[key].name} o'chirildi"
    else:
        await c.answer()
        return
    await db.set_group(chat_id, disabled_roles=",".join(r for r in TOGGLE_ROLES if r in off))
    grp = await db.ensure_group(chat_id)
    try:
        await c.message.edit_reply_markup(reply_markup=K.roles_toggle_kb(grp))
    except TelegramBadRequest:
        pass
    await c.answer(msg + " (keyingi o'yindan)")


# ======================================================================= bot guruhga qo'shilganda
@router.my_chat_member(ChatMemberUpdatedFilter(IS_NOT_MEMBER >> IS_MEMBER))
async def added(e: ChatMemberUpdated):
    await db.ensure_group(e.chat.id, e.chat.title or "")
    await e.answer(
        "👋 Salom! Men <b>Mafia</b> o'yinini olib boraman.\n\n"
        "1️⃣ Meni <b>admin</b> qiling (xabarlarni o'chirish va qadash huquqi bilan).\n"
        "2️⃣ /game — ro'yxatni ochish.\n"
        "3️⃣ Hamma «🎮 Qo'shilish» tugmasini bossin.\n\n"
        "⚙️ /settings — vaqtlar, jamoaviy rejim va boshqalar. 📖 /rules — qoidalar.")


# ======================================================================= jimlik
@router.message(F.from_user)
async def silence(m: Message, bot: Bot):
    if not m.from_user.is_bot:
        try:
            await db.touch_member(m.chat.id, m.from_user.id, m.from_user.full_name)
        except Exception:  # noqa: BLE001
            log.exception("touch_member")
    g = M.by_chat.get(m.chat.id)
    if not g or g.over or g.phase == "lobby" or not g.s.silence:
        return
    p = g.get(m.from_user.id)
    if not p:
        return
    if not p.alive or g.phase == "night":
        try:
            await m.delete()
        except TelegramBadRequest:
            pass
