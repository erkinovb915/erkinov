"""Majburiy obuna va foydalanuvchini bazaga yozish."""
from __future__ import annotations

import logging
import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import CallbackQuery, Message, TelegramObject

from . import db
from . import keyboards as K
from .config import ADMIN_IDS, CHANNELS

log = logging.getLogger(__name__)

# o'yin tugmalari obunani tekshirmaydi — o'yin to'xtab qolmasin
FREE_CALLBACKS = ("na:", "km:", "vt:", "cf:", "subchk:", "kk:")
_cache: dict[int, float] = {}  # uid -> obuna tasdiqlangan vaqt


async def required_channels() -> list[tuple[str, str, str]]:
    """(chat, nomi, havola)"""
    res = []
    for c in CHANNELS:
        name = c.lstrip("@")
        res.append((c, name, f"https://t.me/{name}"))
    try:
        for ch in await db.list_channels():
            name = ch.chat.lstrip("@")
            res.append((ch.chat, name, ch.url or f"https://t.me/{name}"))
    except Exception:  # noqa: BLE001
        log.exception("kanallar")
    return res


async def missing_channels(bot: Bot, uid: int) -> list[tuple[str, str]]:
    if uid in ADMIN_IDS:
        return []
    if time.time() - _cache.get(uid, 0) < 600:
        return []
    miss = []
    for chat, name, url in await required_channels():
        try:
            m = await bot.get_chat_member(chat, uid)
            if m.status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
                miss.append((name, url))
        except Exception:  # noqa: BLE001  (bot kanalda admin emas — o'tkazib yuboramiz)
            log.warning("Kanalni tekshirib bo'lmadi: %s", chat)
    if not miss:
        _cache[uid] = time.time()
    return miss


def forget(uid: int):
    _cache.pop(uid, None)


class UserMiddleware(BaseMiddleware):
    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        user = data.get("event_from_user")
        if user and not user.is_bot:
            try:
                u, new = await db.ensure_user(user.id, user.full_name, user.username)
                data["db_user"], data["is_new"] = u, new
                if u.banned and user.id not in ADMIN_IDS:
                    return None
            except Exception:  # noqa: BLE001
                log.exception("ensure_user")
        return await handler(event, data)


class SubscriptionMiddleware(BaseMiddleware):
    """Faqat shaxsiy chatda ishlaydi."""

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        bot: Bot = data["bot"]
        if isinstance(event, Message):
            if event.chat.type != "private" or not event.from_user:
                return await handler(event, data)
            payload = ""
            if event.text and event.text.startswith("/start "):
                payload = event.text.split(maxsplit=1)[1]
            miss = await missing_channels(bot, event.from_user.id)
            if miss:
                await event.answer("📢 Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling, "
                                   "so'ng «✅ Tekshirish» tugmasini bosing:", reply_markup=K.sub_kb(miss, payload))
                return None
        elif isinstance(event, CallbackQuery):
            if (event.data or "").startswith(FREE_CALLBACKS) or not event.message or event.message.chat.type != "private":
                return await handler(event, data)
            miss = await missing_channels(bot, event.from_user.id)
            if miss:
                await event.answer("Avval kanallarga obuna bo'ling!", show_alert=True)
                await event.message.answer("📢 Obuna bo'ling, so'ng «✅ Tekshirish»:", reply_markup=K.sub_kb(miss))
                return None
        return await handler(event, data)
