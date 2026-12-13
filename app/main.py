"""Ishga tushirish: Telegram bot (polling) + mini ilova serveri bitta jarayonda."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, MenuButtonWebApp, WebAppInfo
from aiohttp import web

from . import db
from .config import BOT_TOKEN, PORT, WEBAPP_URL, Runtime
from .game.manager import M
from .handlers import admin, game, group, payments, user
from .middlewares import SubscriptionMiddleware, UserMiddleware
from .web.server import build_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("mafia")


async def set_commands(bot: Bot):
    await bot.set_my_commands([
        BotCommand(command="start", description="🏠 Bosh menyu"),
        BotCommand(command="app", description="🎮 Mini ilova"),
        BotCommand(command="profile", description="👤 Profil"),
        BotCommand(command="shop", description="🛒 Do'kon"),
        BotCommand(command="bonus", description="🎁 Kunlik bonus"),
        BotCommand(command="party", description="🤝 Do'stlar jamoasi"),
        BotCommand(command="clan", description="🏰 Klan"),
        BotCommand(command="top", description="🏆 Reyting"),
        BotCommand(command="learn", description="🎓 O'yinni o'rganish"),
        BotCommand(command="roles", description="🎭 Rollar"),
        BotCommand(command="rules", description="📖 Qoidalar"),
    ], scope=BotCommandScopeAllPrivateChats())
    await bot.set_my_commands([
        BotCommand(command="game", description="🎲 Ro'yxatni ochish"),
        BotCommand(command="start", description="▶️ Darhol boshlash"),
        BotCommand(command="extend", description="⏳ Ro'yxatni uzaytirish"),
        BotCommand(command="chaqir", description="📢 A'zolarni o'yinga chaqirish (admin)"),
        BotCommand(command="leave", description="🚪 O'yindan chiqish"),
        BotCommand(command="stop", description="⛔️ To'xtatish (admin)"),
        BotCommand(command="settings", description="⚙️ Sozlamalar (admin)"),
        BotCommand(command="top", description="🏆 Reyting"),
        BotCommand(command="rules", description="📖 Qoidalar"),
    ], scope=BotCommandScopeAllGroupChats())
    if WEBAPP_URL:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="🎮 O'ynash", web_app=WebAppInfo(url=WEBAPP_URL)))


async def cleanup_loop():
    while True:
        await asyncio.sleep(1800)
        try:
            M.cleanup()
        except Exception:  # noqa: BLE001
            log.exception("cleanup")


async def keepalive_loop():
    """Render bepul tarifida server uxlab qolmasligi uchun o'z manziliga har 10 daqiqada so'rov."""
    import aiohttp
    while True:
        await asyncio.sleep(600)
        if not WEBAPP_URL:
            continue
        try:
            async with aiohttp.ClientSession() as s:
                await s.get(WEBAPP_URL + "/health", timeout=aiohttp.ClientTimeout(total=20))
        except Exception:  # noqa: BLE001
            log.warning("keepalive so'rovi o'tmadi")


async def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN .env faylida ko'rsatilmagan")
    await db.init_db()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    Runtime.bot_username = me.username
    log.info("Bot: @%s", me.username)

    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(UserMiddleware())
    dp.message.middleware(SubscriptionMiddleware())
    dp.callback_query.middleware(SubscriptionMiddleware())
    # tartib muhim: admin -> to'lov -> o'yin tugmalari -> shaxsiy menyu -> o'yin chati -> guruh
    dp.include_routers(admin.router, payments.router, game.router, user.router, group.router)

    runner = web.AppRunner(build_app(bot))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Mini ilova serveri: port %s", PORT)

    await set_commands(bot)
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(keepalive_loop())
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
