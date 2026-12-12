import os

from dotenv import load_dotenv

load_dotenv()


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = {int(x) for x in _list("ADMIN_IDS") if x.lstrip("-").isdigit()}
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///mafia.db")
WEBAPP_URL = os.getenv("WEBAPP_URL", "").rstrip("/")  # https://sizning-domen.onrender.com
PORT = int(os.getenv("PORT", "8080"))
CHANNELS = _list("CHANNELS")  # majburiy obuna: @kanal1,@kanal2
CHAT_URL = os.getenv("CHAT_URL", "")  # o'yinchilar umumiy chati (guruh havolasi)
NEWS_URL = os.getenv("NEWS_URL", "")  # yangiliklar kanali
DEV_MODE = os.getenv("DEV_MODE", "0") == "1"  # brauzerda sinash uchun (prod'da 0)

START_MONEY = 300
TUTORIAL_BONUS = 150

# Do'kon: kalit -> (nomi, emoji, tavsif, narx $, narx 💎)
SHOP = {
    "shield": ("Himoya", "🛡", "Kechasi sizni o'ldirishmoqchi bo'lishsa, bir marta saqlab qoladi.", 400, 2),
    "docs": ("Soxta hujjat", "📁", "Mafiya bo'lsangiz, Komissar tekshirganda «Tinch aholi» bo'lib ko'rinasiz.", 300, 1),
}
CLAN_PRICE = 1500


class Runtime:
    bot_username: str = "MafiaBot"
