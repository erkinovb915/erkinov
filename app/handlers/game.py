"""O'yin tugmalari (tun harakati, ovoz, tasdiq) va o'yin paytidagi shaxsiy yozishmalar."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from .. import keyboards as K
from .. import texts as T
from ..game.manager import M
from ..game.roles import KIND_TEXT, MAFIA

router = Router()


def _game(gid: str):
    g = M.games.get(gid)
    return g if g and not g.over else None


async def _done(c: CallbackQuery, ok: bool, msg: str):
    await c.answer(msg, show_alert=not ok)
    if ok:
        try:
            await c.message.edit_text(f"{c.message.html_text}\n\n✅ <b>{msg}</b>")
        except TelegramBadRequest:
            pass


@router.callback_query(F.data.startswith("km:"))
async def kom_mode(c: CallbackQuery):
    _, gid, kind = c.data.split(":")
    g = _game(gid)
    p = g.get(c.from_user.id) if g else None
    if not g or not p or g.phase != "night" or kind not in g.allowed_kinds(p):
        await c.answer("Hozir bu harakatni qilib bo'lmaydi", show_alert=True)
        return
    emoji, name, question = KIND_TEXT[kind]
    await c.message.edit_text(f"🕵️ <b>{name}</b>\n{question}", reply_markup=K.targets_kb(gid, kind, g.targets(p, kind)))
    await c.answer()


@router.callback_query(F.data.startswith("na:"))
async def night_action(c: CallbackQuery):
    _, gid, kind, target = c.data.split(":")
    g = _game(gid)
    if not g:
        await c.answer("O'yin tugagan", show_alert=True)
        return
    ok, msg = await g.submit_action(c.from_user.id, kind, int(target))
    await _done(c, ok, msg)


@router.callback_query(F.data.startswith("vt:"))
async def vote(c: CallbackQuery):
    _, gid, target = c.data.split(":")
    g = _game(gid)
    if not g:
        await c.answer("O'yin tugagan", show_alert=True)
        return
    ok, msg = await g.submit_vote(c.from_user.id, int(target))
    await _done(c, ok, msg)


@router.callback_query(F.data.startswith("cf:"))
async def confirm(c: CallbackQuery):
    _, gid, yes = c.data.split(":")
    g = _game(gid)
    if not g:
        await c.answer("O'yin tugagan", show_alert=True)
        return
    ok, msg = await g.submit_confirm(c.from_user.id, yes == "1")
    await c.answer(msg, show_alert=not ok)


# ======================================================================= o'yin paytida botga yozish
def _in_game(m: Message) -> bool:
    if m.chat.type != "private" or not m.from_user or not m.text or m.text.startswith("/"):
        return False
    if m.text in T.MENU_BUTTONS:
        return False
    return M.game_of(m.from_user.id) is not None


@router.message(_in_game)
async def game_text(m: Message):
    g = M.game_of(m.from_user.id)
    uid = m.from_user.id
    p = g.get(uid)
    if not p or g.phase == "lobby":
        return await m.answer("⏳ O'yin hali boshlanmadi. Ro'yxat yopilganda rolingizni shu yerda olasiz.")
    if g.mode != "group":
        ok, msg = await g.post_chat(uid, m.text)
        if not ok:
            await m.answer("⚠️ " + msg)
        return
    # guruh o'yini: bot orqali faqat so'nggi so'z, mafiya chati va jamoa chati
    if uid in g.last_words:
        ok, msg = await g.post_chat(uid, m.text)
        return await m.answer("✅ " + msg)
    if not p.alive:
        return await m.answer("💀 Siz o'yindan chiqqansiz. O'yinni guruhda jim kuzating.")
    if p.team == MAFIA and len(g.mafia_alive()) > 1:
        ok, msg = await g.post_chat(uid, m.text, "mafia")
        return await m.answer("📨 Mafiyadoshlaringizga yuborildi" if ok else "⚠️ " + msg)
    if any(a.alive for a in g.allies(p)):
        ok, msg = await g.post_chat(uid, m.text, "party")
        return await m.answer("📨 Jamoadoshlaringizga yuborildi" if ok else "⚠️ " + msg)
    await m.answer("💬 Muhokama guruhda bo'ladi. Bu yerda tugmalar orqali harakat qilasiz.")
