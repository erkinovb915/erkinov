"""Admin panel: statistika, xabar tarqatish, majburiy obuna kanallari, pul berish, ban."""
from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, Message

from .. import db
from ..config import ADMIN_IDS
from ..game.manager import M

router = Router()
router.message.filter(F.chat.type == "private", F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))


class AdminForm(StatesGroup):
    broadcast = State()
    channel = State()


def admin_kb() -> IM:
    return IM(inline_keyboard=[
        [IB(text="📊 Statistika", callback_data="ad:stats"), IB(text="📢 Xabar tarqatish", callback_data="ad:bc")],
        [IB(text="📡 Majburiy obuna", callback_data="ad:ch")],
    ])


@router.message(Command("admin"))
async def admin(m: Message):
    await m.answer("🛠 <b>Admin panel</b>\n\n"
                   "Qo'shimcha buyruqlar:\n<code>/give ID summa [olmos]</code> — pul/olmos berish\n"
                   "<code>/ban ID</code>, <code>/unban ID</code>", reply_markup=admin_kb())


@router.callback_query(F.data == "ad:stats")
async def stats(c: CallbackQuery):
    s = await db.stats()
    live = sum(1 for g in M.games.values() if not g.over)
    await c.message.answer(
        f"📊 <b>Statistika</b>\n👤 Foydalanuvchilar: {s['users']}\n👥 Guruhlar: {s['groups']}\n"
        f"🎮 O'ynalgan o'yinlar: {s['games']}\n🏰 Klanlar: {s['clans']}\n"
        f"🔴 Hozir ketayotgan o'yinlar: {live}\n🚪 Xonalar: {len(M.rooms)}\n🤝 Partylar: {len(M.parties)}")
    await c.answer()


@router.callback_query(F.data == "ad:bc")
async def bc_start(c: CallbackQuery, state: FSMContext):
    await state.set_state(AdminForm.broadcast)
    await c.message.answer("📢 Tarqatiladigan xabarni yuboring (matn, rasm, video — istalgani). Bekor qilish: /cancel")
    await c.answer()


@router.message(AdminForm.broadcast)
async def bc_send(m: Message, state: FSMContext, bot: Bot):
    if m.text == "/cancel":
        await state.clear()
        await m.answer("Bekor qilindi")
        return
    await state.clear()
    ids = await db.all_user_ids()
    await m.answer(f"⏳ {len(ids)} ta foydalanuvchiga yuborilmoqda...")
    ok = 0
    for uid in ids:
        try:
            await bot.copy_message(uid, m.chat.id, m.message_id)
            ok += 1
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(0.04)
    await m.answer(f"✅ Yuborildi: {ok}/{len(ids)}")


@router.callback_query(F.data == "ad:ch")
async def channels(c: CallbackQuery):
    chs = await db.list_channels()
    rows = [[IB(text=f"❌ {ch.chat}", callback_data=f"ad:del:{ch.chat}")] for ch in chs]
    rows.append([IB(text="➕ Kanal qo'shish", callback_data="ad:add")])
    await c.message.answer("📡 Majburiy obuna kanallari (bot o'sha kanalda admin bo'lishi shart).\n"
                           "O'chirish uchun bosing:", reply_markup=IM(inline_keyboard=rows))
    await c.answer()


@router.callback_query(F.data == "ad:add")
async def ch_add(c: CallbackQuery, state: FSMContext):
    await state.set_state(AdminForm.channel)
    await c.message.answer("Kanalni shunday yuboring:\n<code>@kanal_username</code>\nyoki yopiq kanal uchun:\n"
                           "<code>-1001234567890 https://t.me/+taklif_havolasi</code>")
    await c.answer()


@router.message(AdminForm.channel, F.text)
async def ch_save(m: Message, state: FSMContext):
    parts = m.text.split()
    chat = parts[0]
    url = parts[1] if len(parts) > 1 else f"https://t.me/{chat.lstrip('@')}"
    await db.add_channel(chat, url)
    await state.clear()
    await m.answer(f"✅ {chat} qo'shildi")


@router.callback_query(F.data.startswith("ad:del:"))
async def ch_del(c: CallbackQuery):
    chat = c.data.split(":", 2)[2]
    await db.del_channel(chat)
    await c.answer(f"{chat} o'chirildi", show_alert=True)


@router.message(Command("give"))
async def give(m: Message, command: CommandObject):
    try:
        parts = (command.args or "").split()
        uid, money = int(parts[0]), int(parts[1])
        dia = int(parts[2]) if len(parts) > 2 else 0
    except (ValueError, IndexError):
        await m.answer("Format: <code>/give ID summa [olmos]</code>")
        return
    await db.add_user(uid, money=money, diamonds=dia)
    await m.answer(f"✅ {uid}: +{money}$ +{dia}💎")


@router.message(Command("ban", "unban"))
async def ban(m: Message, command: CommandObject):
    try:
        uid = int((command.args or "").split()[0])
    except (ValueError, IndexError):
        await m.answer("Format: <code>/ban ID</code>")
        return
    banned = m.text.startswith("/ban")
    await db.set_user(uid, banned=banned)
    await m.answer(f"✅ {uid} {'bloklandi' if banned else 'blokdan chiqarildi'}")
