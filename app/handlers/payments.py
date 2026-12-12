"""Telegram Stars orqali olmos sotib olish."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.types import (CallbackQuery, InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, LabeledPrice,
                           Message, PreCheckoutQuery)

from .. import db

router = Router()

# olmos soni -> Stars narxi
PACKS = {10: 50, 30: 135, 50: 200, 100: 360}


def packs_kb() -> IM:
    rows, row = [], []
    for d, stars in PACKS.items():
        row.append(IB(text=f"💎 {d} — ⭐ {stars}", callback_data=f"pay:{d}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return IM(inline_keyboard=rows)


@router.callback_query(F.data == "stars")
async def stars(c: CallbackQuery):
    await c.message.answer("💎 <b>Olmos sotib olish</b>\nTelegram Stars bilan to'lov — olmos darhol hisobingizga tushadi.",
                           reply_markup=packs_kb())
    await c.answer()


def invoice_args(d: int) -> dict:
    return dict(title=f"{d} ta olmos", description=f"Mafia o'yini uchun {d} 💎 olmos", payload=f"dia_{d}",
                currency="XTR", prices=[LabeledPrice(label=f"{d} 💎", amount=PACKS[d])], provider_token="")


@router.callback_query(F.data.startswith("pay:"))
async def pay(c: CallbackQuery, bot: Bot):
    d = int(c.data.split(":")[1])
    if d not in PACKS:
        await c.answer()
        return
    await bot.send_invoice(c.from_user.id, **invoice_args(d))
    await c.answer()


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    ok = q.invoice_payload.startswith("dia_") and int(q.invoice_payload[4:]) in PACKS
    await q.answer(ok=ok, error_message=None if ok else "Noto'g'ri to'lov")


@router.message(F.successful_payment)
async def paid(m: Message):
    payload = m.successful_payment.invoice_payload
    if payload.startswith("dia_"):
        d = int(payload[4:])
        await db.add_user(m.from_user.id, diamonds=d)
        await m.answer(f"✅ To'lov qabul qilindi! +{d} 💎 hisobingizga tushdi.")
