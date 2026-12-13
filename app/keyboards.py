from aiogram.types import (InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, KeyboardButton as KB,
                           ReplyKeyboardMarkup as RM, WebAppInfo)

from . import texts as T
from .config import CHAT_URL, SHOP, WEBAPP_URL, Runtime


def bot_link(payload: str = "") -> str:
    return f"https://t.me/{Runtime.bot_username}" + (f"?start={payload}" if payload else "")


def main_menu() -> RM:
    first = [KB(text=T.BTN_PLAY, web_app=WebAppInfo(url=WEBAPP_URL))] if WEBAPP_URL else [KB(text=T.BTN_GROUP)]
    rows = [
        first,
        [KB(text=T.BTN_PROFILE), KB(text=T.BTN_SHOP)],
        [KB(text=T.BTN_TOP), KB(text=T.BTN_GUIDE)],
        [KB(text=T.BTN_LEARN)] + ([KB(text=T.BTN_GROUP)] if WEBAPP_URL else []) + ([KB(text=T.BTN_CHAT)] if CHAT_URL else []),
    ]
    return RM(keyboard=rows, resize_keyboard=True)


def know_kb() -> IM:
    return IM(inline_keyboard=[
        [IB(text="🆕 Yo'q, o'rgating", callback_data="tut:0")],
        [IB(text="😎 Ha, bilaman", callback_data="tut:skip")],
    ])


def tutorial_kb(i: int, total: int) -> IM:
    row = []
    if i > 0:
        row.append(IB(text="◀️ Orqaga", callback_data=f"tut:{i - 1}"))
    if i < total - 1:
        row.append(IB(text="Keyingi ▶️", callback_data=f"tut:{i + 1}"))
    else:
        row.append(IB(text="✅ Sinovdan o'tish", callback_data="quiz:0"))
    return IM(inline_keyboard=[row, [IB(text="⏭ O'tkazib yuborish", callback_data="tut:skip")]])


def quiz_kb(q: int, options: list[str]) -> IM:
    return IM(inline_keyboard=[[IB(text=o, callback_data=f"qa:{q}:{i}")] for i, o in enumerate(options)])


def after_tutorial_kb() -> IM:
    rows = []
    if WEBAPP_URL:
        rows.append([IB(text="🤖 Botlar bilan mashq qilish", web_app=WebAppInfo(url=WEBAPP_URL + "/?practice=1"))])
    rows.append([IB(text="👥 Botni guruhga qo'shish", url=f"https://t.me/{Runtime.bot_username}?startgroup=true")])
    return IM(inline_keyboard=rows)


def sub_kb(channels: list[tuple[str, str]], payload: str = "") -> IM:
    rows = [[IB(text=f"📢 {name}", url=url)] for name, url in channels]
    rows.append([IB(text="✅ Tekshirish", callback_data=f"subchk:{payload}")])
    return IM(inline_keyboard=rows)


def shop_kb() -> IM:
    rows = []
    for key, (name, emoji, _d, price, dprice) in SHOP.items():
        rows.append([IB(text=f"{emoji} {name} — {price}$", callback_data=f"buy:{key}:m"),
                     IB(text=f"{dprice}💎", callback_data=f"buy:{key}:d")])
    return IM(inline_keyboard=rows)


def join_kb(chat_id: int) -> IM:
    return IM(inline_keyboard=[[IB(text="🎮 Qo'shilish", url=bot_link(f"join_{chat_id}"))]])


def to_bot_kb() -> IM:
    return IM(inline_keyboard=[[IB(text="🤖 Botga o'tish", url=bot_link())]])


def targets_kb(gid: str, kind: str, players) -> IM:
    rows, row = [], []
    for p in players:
        row.append(IB(text=p.name, callback_data=f"na:{gid}:{kind}:{p.uid}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return IM(inline_keyboard=rows)


def kom_kb(gid: str) -> IM:
    return IM(inline_keyboard=[[IB(text="🔍 Tekshirish", callback_data=f"km:{gid}:check"),
                                IB(text="🔫 Otish", callback_data=f"km:{gid}:shoot")]])


def vote_kb(gid: str, players) -> IM:
    rows, row = [], []
    for p in players:
        row.append(IB(text=p.name, callback_data=f"vt:{gid}:{p.uid}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([IB(text="⏭ O'tkazib yuborish", callback_data=f"vt:{gid}:0")])
    return IM(inline_keyboard=rows)


def confirm_kb(gid: str, yes: int, no: int) -> IM:
    return IM(inline_keyboard=[[IB(text=f"👍 {yes}", callback_data=f"cf:{gid}:1"),
                                IB(text=f"👎 {no}", callback_data=f"cf:{gid}:0")]])


SETTINGS_FIELDS = {
    "reg_time": ("⏳ Ro'yxat", [60, 90, 120, 180], "s"),
    "night_time": ("🌙 Tun", [30, 45, 60, 90], "s"),
    "day_time": ("☀️ Muhokama", [45, 60, 90, 120, 180], "s"),
    "vote_time": ("🗳 Ovoz", [30, 40, 60], "s"),
    "min_players": ("👥 Min o'yinchi", [4, 5, 6, 8], ""),
    "team_mode": ("🤝 Jamoaviy rejim", [False, True], "b"),
    "items": ("🛡 Buyumlar", [True, False], "b"),
    "silence": ("🤫 Jimlik (o'liklar, tun)", [True, False], "b"),
}


def settings_kb(g) -> IM:
    rows = []
    for f, (label, _opts, kind) in SETTINGS_FIELDS.items():
        v = getattr(g, f)
        val = ("✅" if v else "❌") if kind == "b" else f"{v}{kind}"
        rows.append([IB(text=f"{label}: {val}", callback_data=f"gs:{f}")])
    off = [r for r in (getattr(g, "disabled_roles", "") or "").split(",") if r]
    add = [r for r in (getattr(g, "forced_roles", "") or "").split(",") if r]
    parts = ([f"+{len(add)}"] if add else []) + ([f"-{len(off)}"] if off else [])
    state = " ".join(parts) or "avtomatik"
    rows.append([IB(text=f"🎭 Rollar ({state})", callback_data="gs:roles")])
    rows.append([IB(text="✖️ Yopish", callback_data="gs:close")])
    return IM(inline_keyboard=rows)


ROLE_MARK = {"auto": "✅", "add": "➕", "off": "❌"}


def role_state(key: str, off: set, add: set) -> str:
    return "off" if key in off else "add" if key in add else "auto"


def roles_toggle_kb(g) -> IM:
    from .game.roles import ROLES, TOGGLE_ROLES, parse_roles, role_min_players
    off = parse_roles(getattr(g, "disabled_roles", ""))
    add = parse_roles(getattr(g, "forced_roles", ""))
    need = role_min_players()
    rows, row = [], []
    for r in TOGGLE_ROLES:
        role = ROLES[r]
        mark = ROLE_MARK[role_state(r, off, add)]
        row.append(IB(text=f"{mark} {role.emoji} {role.name} ({need.get(r, 4)}+)", callback_data=f"gr:{r}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([IB(text="➕ Hammasini qo'shish", callback_data="gr:__add"),
                 IB(text="✅ Avtomatik", callback_data="gr:__all")])
    rows.append([IB(text="⬅️ Orqaga", callback_data="gs:back")])
    return IM(inline_keyboard=rows)
