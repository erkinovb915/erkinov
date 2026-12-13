"""Shaxsiy chat: start, o'rgatish, profil, do'kon, reyting, jamoa (party), klan, bonus."""
from __future__ import annotations

import random

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton as IB, InlineKeyboardMarkup as IM, Message, WebAppInfo

from .. import db
from .. import keyboards as K
from .. import texts as T
from ..config import CHAT_URL, CLAN_PRICE, SHOP, TUTORIAL_BONUS, WEBAPP_URL, Runtime
from ..game.engine import esc
from ..game.manager import M, Party
from ..middlewares import forget, missing_channels
from .group import join_group_game

router = Router()
router.message.filter(F.chat.type == "private")

BONUS_RANGE = (50, 150)
ACTIVE_ROLE_PRICE = (500, 3)  # ($, 💎)
CHEST_PRICE = 2  # 💎
EXCHANGE_RATE = 120  # 1💎 = 120$


class ClanForm(StatesGroup):
    name = State()


# ======================================================================= start
@router.message(CommandStart())
async def cmd_start(m: Message, command: CommandObject, bot: Bot, state: FSMContext, is_new: bool = False):
    await state.clear()
    arg = (command.args or "").strip()
    u = await db.get_user(m.from_user.id)
    if arg.startswith("join_"):
        try:
            chat_id = int(arg[5:])
        except ValueError:
            chat_id = 0
        ok, msg = await join_group_game(bot, m.from_user, chat_id)
        await m.answer(msg, reply_markup=K.main_menu())
        if ok and u and not u.tutorial_done and u.games == 0:
            await m.answer("🎓 Siz yangi o'yinchisiz. O'yin boshlanguncha qisqa darsni ko'rib oling — 1 daqiqa:",
                           reply_markup=K.know_kb())
        return
    if arg.startswith("party_"):
        ok, msg, party = M.join_party(m.from_user.id, m.from_user.full_name, arg[6:])
        if ok:
            await m.answer(f"🤝 Siz jamoaga qo'shildingiz!\n\n{party_text(party)}", reply_markup=party_kb(party))
            for uid in party.members:
                if uid != m.from_user.id:
                    try:
                        await bot.send_message(uid, f"👋 {esc(m.from_user.full_name)} jamoangizga qo'shildi!")
                    except Exception:  # noqa: BLE001
                        pass
        else:
            await m.answer("❌ " + msg)
        return
    if arg.startswith("room_") and WEBAPP_URL:
        await m.answer("🎮 Xonaga kirish uchun tugmani bosing:", reply_markup=IM(inline_keyboard=[[
            IB(text="🚪 Xonaga kirish", web_app=WebAppInfo(url=f"{WEBAPP_URL}/?room={arg[5:]}"))]]))
        return
    name = esc(m.from_user.first_name or "do'st")
    if is_new or (u and not u.tutorial_done and u.games == 0):
        await m.answer(T.WELCOME_NEW.format(name=name), reply_markup=K.know_kb())
    else:
        await m.answer(T.WELCOME_BACK.format(name=name), reply_markup=K.main_menu())


@router.callback_query(F.data.startswith("subchk:"))
async def sub_check(c: CallbackQuery, bot: Bot):
    forget(c.from_user.id)
    miss = await missing_channels(bot, c.from_user.id)
    if miss:
        await c.answer("Hali hamma kanallarga obuna bo'lmadingiz!", show_alert=True)
        return
    await c.message.delete()
    payload = c.data.split(":", 1)[1]
    if payload.startswith("join_"):
        try:
            ok, msg = await join_group_game(bot, c.from_user, int(payload[5:]))
        except ValueError:
            msg = "Havola noto'g'ri"
        await c.message.answer(msg, reply_markup=K.main_menu())
    else:
        await c.message.answer("✅ Rahmat! Endi botdan foydalanishingiz mumkin.", reply_markup=K.main_menu())
    await c.answer()


# ======================================================================= o'rgatish
@router.message(F.text == T.BTN_LEARN)
@router.message(Command("learn"))
async def learn(m: Message):
    title, body = T.TUTORIAL[0]
    await m.answer(f"<b>{title}</b>  (1/{len(T.TUTORIAL)})\n\n{body}", reply_markup=K.tutorial_kb(0, len(T.TUTORIAL)))


@router.callback_query(F.data.startswith("tut:"))
async def tutorial(c: CallbackQuery):
    arg = c.data.split(":")[1]
    if arg == "skip":
        await db.set_user(c.from_user.id, tutorial_done=True)
        await c.message.edit_text("😎 Ajoyib! Unda to'g'ri o'yinga. Quyidagi menyudan tanlang.\n\n"
                                  "Biror narsani unutsangiz: /rules — qoidalar, /roles — rollar.")
        await c.message.answer("👇", reply_markup=K.main_menu())
        await c.answer()
        return
    i = max(0, min(int(arg), len(T.TUTORIAL) - 1))
    title, body = T.TUTORIAL[i]
    await c.message.edit_text(f"<b>{title}</b>  ({i + 1}/{len(T.TUTORIAL)})\n\n{body}",
                              reply_markup=K.tutorial_kb(i, len(T.TUTORIAL)))
    await c.answer()


@router.callback_query(F.data.startswith("quiz:"))
async def quiz(c: CallbackQuery):
    q = int(c.data.split(":")[1])
    text, opts, _ = T.QUIZ[q]
    await c.message.edit_text(f"🧠 <b>Kichik sinov</b> ({q + 1}/{len(T.QUIZ)})\n\n{text}", reply_markup=K.quiz_kb(q, opts))
    await c.answer()


@router.callback_query(F.data.startswith("qa:"))
async def quiz_answer(c: CallbackQuery):
    _, q, a = c.data.split(":")
    q, a = int(q), int(a)
    text, opts, right = T.QUIZ[q]
    if a == right:
        await c.answer("✅ To'g'ri!")
    else:
        await c.answer(f"❌ To'g'ri javob: {opts[right]}", show_alert=True)
    if q + 1 < len(T.QUIZ):
        nt, nopts, _ = T.QUIZ[q + 1]
        await c.message.edit_text(f"🧠 <b>Kichik sinov</b> ({q + 2}/{len(T.QUIZ)})\n\n{nt}", reply_markup=K.quiz_kb(q + 1, nopts))
        return
    u = await db.get_user(c.from_user.id)
    bonus = ""
    if u and not u.tutorial_done:
        await db.add_user(c.from_user.id, money=TUTORIAL_BONUS)
        bonus = f"\n\n🎁 O'rganganingiz uchun sovg'a: <b>+{TUTORIAL_BONUS}$</b>"
    await db.set_user(c.from_user.id, tutorial_done=True)
    await c.message.edit_text(
        "🎉 <b>Tabriklaymiz, siz tayyorsiz!</b>" + bonus +
        "\n\nBirinchi o'yinlaringizda bot sizga qo'shimcha 💡 maslahatlar berib turadi.\n"
        "Eng yaxshi boshlanish — botlar bilan mashq o'yini yoki do'stlaringiz bilan guruhda o'ynash.",
        reply_markup=K.after_tutorial_kb())
    await c.message.answer("👇 Asosiy menyu", reply_markup=K.main_menu())


# ======================================================================= ma'lumot
@router.message(F.text == T.BTN_GUIDE)
@router.message(Command("rules", "help"))
async def rules(m: Message):
    await m.answer(T.RULES + "\n\n" + T.COMMANDS_HELP, reply_markup=IM(inline_keyboard=[
        [IB(text="🎭 Rollar", callback_data="roles"), IB(text="🎓 Darsni qayta ko'rish", callback_data="tut:0")]]))


@router.message(Command("roles"))
async def roles(m: Message):
    await m.answer(T.roles_text())


@router.callback_query(F.data == "roles")
async def roles_cb(c: CallbackQuery):
    await c.message.answer(T.roles_text())
    await c.answer()


@router.message(F.text == T.BTN_GROUP)
async def group_info(m: Message):
    await m.answer(
        "👥 <b>Guruhda o'ynash</b>\n\n"
        "1. Botni guruhingizga qo'shing (pastdagi tugma).\n"
        "2. Uni <b>admin</b> qiling: «Xabarlarni o'chirish» va «Xabarlarni qadash» huquqlari bilan.\n"
        "3. Guruhda /game yozing — ro'yxat ochiladi.\n"
        "4. Hamma «🎮 Qo'shilish» tugmasini bosadi. Vaqt tugaganda o'yin o'zi boshlanadi.\n\n"
        "🤝 <b>Jamoaviy rejim:</b> admin /settings da yoqadi. Shunda /party orqali tuzilgan do'stlar "
        "doim bir tomonda o'ynaydi va kechasi bot orqali o'zaro gaplasha oladi.",
        reply_markup=IM(inline_keyboard=[[IB(text="➕ Guruhga qo'shish",
                                             url=f"https://t.me/{Runtime.bot_username}?startgroup=true")]]
                        + ([[IB(text="💬 O'yinchilar chati", url=CHAT_URL)]] if CHAT_URL else [])))


@router.message(F.text == T.BTN_CHAT)
async def chat_link(m: Message):
    if CHAT_URL:
        await m.answer("💬 O'yinchilar chati:", reply_markup=IM(inline_keyboard=[[IB(text="Kirish", url=CHAT_URL)]]))


@router.message(Command("app"))
async def app_cmd(m: Message):
    if not WEBAPP_URL:
        await m.answer("Mini ilova hali sozlanmagan (WEBAPP_URL).")
        return
    await m.answer("🎮 Mafia mini ilovasi: o'yin xonalari, jamoa, mashq, profil, do'kon, reyting va rollar.",
                   reply_markup=IM(inline_keyboard=[[IB(text="🎮 Ilovani ochish", web_app=WebAppInfo(url=WEBAPP_URL))]]))


# ======================================================================= profil
async def profile_text(uid: int) -> str:
    u = await db.get_user(uid)
    if not u:
        return "Profil topilmadi"
    rank = await db.user_rank(uid)
    wr = round(u.wins * 100 / u.games) if u.games else 0
    clan = await db.get_clan(u.clan_id) if u.clan_id else None
    party = M.party_of(uid)
    lines = [
        f"👤 <b>{esc(u.name)}</b>",
        f"🆔 <code>{u.id}</code>",
        f"🏅 Unvon: {T.title_for(u.rating)}",
        "",
        f"💵 Pul: <b>{u.money}$</b>    💎 Olmos: <b>{u.diamonds}</b>",
        f"⭐️ Reyting: <b>{u.rating}</b> (#{rank})",
        f"🎮 O'yinlar: {u.games}   🏆 G'alabalar: {u.wins} ({wr}%)",
        "",
        f"🛡 Himoya: {u.shield}    📁 Hujjat: {u.docs}",
        f"🎭 Aktiv rol: {active_role_name(u.active_role)}",
        f"🏰 Klan: {clan.emoji + ' ' + esc(clan.name) if clan else '—'}",
        f"🤝 Jamoa: {', '.join(esc(n) for n in party.members.values()) if party else '—'}",
    ]
    return "\n".join(lines)


def active_role_name(key: str | None) -> str:
    from ..game.roles import ROLES
    r = ROLES.get(key or "")
    return f"{r.emoji} {r.name}" if r else "—"


def profile_kb() -> IM:
    return IM(inline_keyboard=[
        [IB(text="🎁 Kunlik bonus", callback_data="bonus"), IB(text="🛒 Do'kon", callback_data="shop")],
        [IB(text="🤝 Jamoa (party)", callback_data="pt:show"), IB(text="🏰 Klan", callback_data="cl:show")],
        [IB(text="💎 Olmos sotib olish", callback_data="stars")],
        [IB(text=("💡 Maslahatlar: o'chirish"), callback_data="hints")],
    ])


@router.message(F.text == T.BTN_PROFILE)
@router.message(Command("profile"))
async def profile(m: Message):
    await m.answer(await profile_text(m.from_user.id), reply_markup=profile_kb())


@router.callback_query(F.data == "hints")
async def toggle_hints(c: CallbackQuery):
    u = await db.get_user(c.from_user.id)
    await db.set_user(c.from_user.id, hints=not u.hints)
    await c.answer("💡 Maslahatlar " + ("o'chirildi" if u.hints else "yoqildi"), show_alert=True)


@router.message(Command("bonus"))
async def bonus_cmd(m: Message):
    await m.answer(await give_bonus(m.from_user.id))


@router.callback_query(F.data == "bonus")
async def bonus_cb(c: CallbackQuery):
    await c.answer(await give_bonus(c.from_user.id), show_alert=True)


async def give_bonus(uid: int) -> str:
    amount = random.randint(*BONUS_RANGE)
    ok, wait = await db.claim_bonus(uid, amount)
    if ok:
        return f"🎁 Kunlik bonus: +{amount}$! Ertaga yana keling."
    return f"⏳ Bonusni olgansiz. Keyingisi {wait // 3600} soat {wait % 3600 // 60} daqiqadan keyin."


# ======================================================================= do'kon
def shop_text(u) -> str:
    lines = ["🛒 <b>Do'kon</b>", f"Sizda: 💵 {u.money}$  💎 {u.diamonds}", ""]
    for key, (name, emoji, desc, price, dprice) in SHOP.items():
        have = getattr(u, key)
        lines.append(f"{emoji} <b>{name}</b> — {price}$ yoki {dprice}💎 (sizda: {have})\n<i>{desc}</i>\n")
    lines.append(f"🎁 <b>Sirli sandiq</b> — {CHEST_PRICE}💎\n<i>Ichidan tasodifiy: pul, Himoya, Hujjat yoki olmos.</i>\n")
    lines.append(f"🎭 <b>Aktiv rol</b> — {ACTIVE_ROLE_PRICE[0]}$ yoki {ACTIVE_ROLE_PRICE[1]}💎 (sizda: {active_role_name(u.active_role)})\n"
                 "<i>Xohlagan rolingizni tanlaysiz. U o'yinda bo'lsa, sizga tushadi. Rol o'yinda bo'lmasa, "
                 "keyingi o'yinga saqlanadi.</i>\n")
    lines.append(f"💱 <b>Almashtirish</b>: 1💎 = {EXCHANGE_RATE}$")
    return "\n".join(lines)


def shop_full_kb() -> IM:
    kb = K.shop_kb()
    kb.inline_keyboard.append([IB(text=f"🎁 Sandiq — {CHEST_PRICE}💎", callback_data="chest"),
                               IB(text=f"💱 1💎 → {EXCHANGE_RATE}$", callback_data="exch")])
    kb.inline_keyboard.append([IB(text=f"🎭 Aktiv rol tanlash", callback_data="ar:menu")])
    kb.inline_keyboard.append([IB(text="💎 Olmos sotib olish (⭐ Stars)", callback_data="stars")])
    return kb


# ======================================================================= aktiv rol
def active_roles_kb() -> IM:
    from ..game.roles import PICKABLE_ROLES, ROLES, role_min_players
    need = role_min_players()
    rows, row = [], []
    for r in PICKABLE_ROLES:
        row.append(IB(text=f"{ROLES[r].emoji} {ROLES[r].name} ({need.get(r, 4)}+)", callback_data=f"ar:pick:{r}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([IB(text="⬅️ Do'konga qaytish", callback_data="shop")])
    return IM(inline_keyboard=rows)


@router.callback_query(F.data.startswith("ar:"))
async def active_role_cb(c: CallbackQuery):
    from ..game.roles import PICKABLE_ROLES, ROLES, TEAM_NAMES, role_min_players
    parts = c.data.split(":")
    uid = c.from_user.id
    u = await db.get_user(uid)
    if parts[1] == "menu":
        await c.message.answer(
            f"🎭 <b>Aktiv rol</b>\nHozirgi: {active_role_name(u.active_role)}\n\n"
            "Qaysi rolda o'ynashni xohlaysiz? Qavsda — rol nechta o'yinchidan boshlab o'yinda bo'lishi.\n"
            f"Narxi: {ACTIVE_ROLE_PRICE[0]}$ yoki {ACTIVE_ROLE_PRICE[1]}💎 (bir o'yin uchun).",
            reply_markup=active_roles_kb())
    elif parts[1] == "pick" and parts[2] in PICKABLE_ROLES:
        r = ROLES[parts[2]]
        need = role_min_players().get(r.key, 4)
        warn = "\n⚠️ Sizda allaqachon aktiv rol bor — yangisi uning o'rniga yoziladi." if u.active_role else ""
        await c.message.edit_text(
            f"{r.emoji} <b>{r.name}</b> ({TEAM_NAMES[r.team]})\n{r.desc}\n\n"
            f"📌 Bu rol o'yinda {need} va undan ko'p o'yinchi bo'lganda chiqadi.{warn}",
            reply_markup=IM(inline_keyboard=[
                [IB(text=f"💵 {ACTIVE_ROLE_PRICE[0]}$", callback_data=f"ar:buy:{r.key}:m"),
                 IB(text=f"💎 {ACTIVE_ROLE_PRICE[1]}", callback_data=f"ar:buy:{r.key}:d")],
                [IB(text="⬅️ Orqaga", callback_data="ar:menu")]]))
    elif parts[1] == "buy" and parts[2] in PICKABLE_ROLES:
        cur = parts[3]
        ok = await db.spend(uid, money=ACTIVE_ROLE_PRICE[0] if cur == "m" else 0,
                            diamonds=ACTIVE_ROLE_PRICE[1] if cur == "d" else 0)
        if not ok:
            await c.answer("❌ Mablag' yetarli emas", show_alert=True)
            return
        await db.set_user(uid, active_role=parts[2])
        r = ROLES[parts[2]]
        await c.message.edit_text(f"✅ Aktiv rol tanlandi: <b>{r.emoji} {r.name}</b>\n"
                                  "Keyingi o'yinda bu rol bo'lsa — u sizga tushadi.")
    await c.answer()


@router.message(F.text == T.BTN_SHOP)
@router.message(Command("shop"))
async def shop(m: Message):
    u = await db.get_user(m.from_user.id)
    await m.answer(shop_text(u), reply_markup=shop_full_kb())


@router.callback_query(F.data == "shop")
async def shop_cb(c: CallbackQuery):
    u = await db.get_user(c.from_user.id)
    await c.message.answer(shop_text(u), reply_markup=shop_full_kb())
    await c.answer()


async def refresh_shop(c: CallbackQuery):
    u = await db.get_user(c.from_user.id)
    try:
        await c.message.edit_text(shop_text(u), reply_markup=shop_full_kb())
    except Exception:  # noqa: BLE001
        pass


@router.callback_query(F.data.startswith("buy:"))
async def buy(c: CallbackQuery):
    _, key, cur = c.data.split(":")
    if key not in SHOP:
        await c.answer()
        return
    name, emoji, _d, price, dprice = SHOP[key]
    ok = await db.spend(c.from_user.id, money=price if cur == "m" else 0, diamonds=dprice if cur == "d" else 0,
                        **{key: 1})
    await c.answer(f"✅ {emoji} {name} sotib olindi!" if ok else "❌ Mablag' yetarli emas", show_alert=not ok)
    if ok:
        await refresh_shop(c)


CHEST_PRIZES = [("money", 80, 35), ("money", 200, 20), ("money", 500, 6), ("shield", 1, 15), ("docs", 1, 15),
                ("diamonds", 3, 7), ("diamonds", 6, 2)]
PRIZE_NAMES = {"money": "💵 {}$", "shield": "🛡 Himoya ×{}", "docs": "📁 Hujjat ×{}", "diamonds": "💎 {} olmos"}


async def open_chest(uid: int) -> tuple[bool, str]:
    kind, amount, _w = random.choices(CHEST_PRIZES, weights=[w for *_x, w in CHEST_PRIZES])[0]
    ok = await db.spend(uid, diamonds=CHEST_PRICE, **{kind: amount})
    if not ok:
        return False, f"❌ Sandiq uchun {CHEST_PRICE}💎 kerak"
    return True, "🎁 Sandiqdan chiqdi: " + PRIZE_NAMES[kind].format(amount)


@router.callback_query(F.data == "chest")
async def chest(c: CallbackQuery):
    ok, text = await open_chest(c.from_user.id)
    await c.answer(text, show_alert=True)
    if ok:
        await refresh_shop(c)


@router.callback_query(F.data == "exch")
async def exchange(c: CallbackQuery):
    ok = await db.spend(c.from_user.id, diamonds=1, money=-EXCHANGE_RATE)
    await c.answer(f"✅ +{EXCHANGE_RATE}$" if ok else "❌ Olmos yetarli emas", show_alert=not ok)
    if ok:
        await refresh_shop(c)


# ======================================================================= reyting
@router.message(F.text == T.BTN_TOP)
@router.message(Command("top"))
async def top(m: Message):
    await m.answer(await top_text(), reply_markup=IM(inline_keyboard=[[IB(text="🏰 Klanlar reytingi", callback_data="cl:top")]]))


async def top_text() -> str:
    users = await db.top_users(15)
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Eng yaxshi o'yinchilar</b>\n"]
    for i, u in enumerate(users):
        mark = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{mark} {esc(u.name)} — ⭐️ {u.rating}  ({u.wins}/{u.games})")
    if not users:
        lines.append("Hali o'yinlar bo'lmagan. Birinchi bo'ling!")
    return "\n".join(lines)


# ======================================================================= party (jamoa)
def party_text(p: Party) -> str:
    names = "\n".join(f"{'👑' if uid == p.leader else '•'} {esc(n)}" for uid, n in p.members.items())
    return (f"🤝 <b>Jamoangiz</b> (kod: <code>{p.id}</code>, {len(p.members)}/{Party.MAX})\n{names}\n\n"
            "Jamoaviy rejimdagi guruh o'yinlarida va jamoa xonalarida siz <b>doim bir tomonda</b> bo'lasiz "
            "hamda kechasi botga yozib o'zaro gaplasha olasiz.\n\n"
            f"Do'stingizni taklif qilish havolasi:\n{K.bot_link('party_' + p.id)}")


def party_kb(p: Party | None) -> IM:
    if not p:
        return IM(inline_keyboard=[[IB(text="➕ Jamoa tuzish", callback_data="pt:new")]])
    return IM(inline_keyboard=[
        [IB(text="📨 Do'stni taklif qilish", url=f"https://t.me/share/url?url={K.bot_link('party_' + p.id)}"
                                                 "&text=Mafiada%20mening%20jamoamga%20qo'shil!")],
        [IB(text="🚪 Jamoadan chiqish", callback_data="pt:leave")]])


@router.message(Command("party", "jamoa"))
async def party_cmd(m: Message):
    p = M.party_of(m.from_user.id)
    if p:
        await m.answer(party_text(p), reply_markup=party_kb(p))
    else:
        await m.answer("🤝 <b>Jamoa (party)</b>\n\nDo'stlaringiz bilan 30 kishigacha jamoa tuzing. "
                       "Jamoaviy rejimda siz doim bir tomonda o'ynaysiz: hammangiz tinch aholi yoki hammangiz mafiya! "
                       "Jamoa mafiya o'rinlaridan katta bo'lsa, tinch aholi tomonda o'ynaydi.",
                       reply_markup=party_kb(None))


@router.callback_query(F.data.startswith("pt:"))
async def party_cb(c: CallbackQuery):
    act = c.data.split(":")[1]
    if act == "new":
        p = M.create_party(c.from_user.id, c.from_user.full_name)
        await c.message.edit_text(party_text(p), reply_markup=party_kb(p))
    elif act == "leave":
        M.leave_party(c.from_user.id)
        await c.message.edit_text("🚪 Siz jamoadan chiqdingiz.", reply_markup=party_kb(None))
    else:
        p = M.party_of(c.from_user.id)
        await c.message.answer(party_text(p) if p else "🤝 Sizda hali jamoa yo'q.", reply_markup=party_kb(p))
    await c.answer()


# ======================================================================= klan
async def clan_view(uid: int) -> tuple[str, IM]:
    u = await db.get_user(uid)
    if u and u.clan_id:
        clan = await db.get_clan(u.clan_id)
        if clan:
            members = await db.clan_members(clan.id)
            ml = "\n".join(f"{'👑' if x.id == clan.owner_id else '•'} {esc(x.name)} — ⭐️ {x.rating}" for x in members[:25])
            text = (f"🏰 <b>{clan.emoji} {esc(clan.name)}</b>\n🏆 Klan ochkolari: <b>{clan.points}</b>\n"
                    f"👥 A'zolar ({len(members)}/20):\n{ml}\n\n"
                    "💬 Klan chati: <code>/k xabar</code> — barcha a'zolarga boradi.\n"
                    "Har bir a'zoning g'alabasi klanga +10 ochko beradi.")
            rows = [[IB(text="🏆 Klanlar reytingi", callback_data="cl:top")]]
            if clan.owner_id == uid:
                rows.append([IB(text="🗑 Klanni tarqatish", callback_data="cl:del")])
            else:
                rows.append([IB(text="🚪 Klandan chiqish", callback_data="cl:leave")])
            return text, IM(inline_keyboard=rows)
    clans = await db.list_clans(10)
    rows = [[IB(text=f"{c['emoji']} {c['name']} — {c['points']}🏆 ({c['members']}/20)", callback_data=f"cl:join:{c['id']}")]
            for c in clans]
    rows.append([IB(text=f"➕ Klan yaratish ({CLAN_PRICE}$)", callback_data="cl:new")])
    return ("🏰 <b>Klanlar</b>\n\nKlan — doimiy jamoa. A'zolar g'alabalari klanga ochko olib keladi, "
            "klan chati orqali gaplashasiz. Qo'shilish uchun klanni tanlang yoki o'zingiznikini yarating."), IM(inline_keyboard=rows)


@router.message(Command("clan", "klan"))
async def clan_cmd(m: Message):
    text, kb = await clan_view(m.from_user.id)
    await m.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("cl:"))
async def clan_cb(c: CallbackQuery, state: FSMContext):
    parts = c.data.split(":")
    act = parts[1]
    uid = c.from_user.id
    if act == "show":
        text, kb = await clan_view(uid)
        await c.message.answer(text, reply_markup=kb)
    elif act == "top":
        clans = await db.list_clans(15)
        lines = ["🏰 <b>Klanlar reytingi</b>\n"] + [
            f"{i}. {x['emoji']} {esc(x['name'])} — 🏆 {x['points']} ({x['members']} a'zo)" for i, x in enumerate(clans, 1)]
        await c.message.answer("\n".join(lines) if clans else "Hali klanlar yo'q.")
    elif act == "new":
        u = await db.get_user(uid)
        if u.clan_id:
            await c.answer("Siz allaqachon klandasiz", show_alert=True)
            return
        if u.money < CLAN_PRICE:
            await c.answer(f"Klan yaratish uchun {CLAN_PRICE}$ kerak", show_alert=True)
            return
        await state.set_state(ClanForm.name)
        await c.message.answer("✏️ Klan nomini yozing (3–20 belgi). Boshida emoji qo'ysangiz, u klan belgisi bo'ladi.\n"
                               "Bekor qilish: /cancel")
    elif act == "join":
        u = await db.get_user(uid)
        if u.clan_id:
            await c.answer("Avval hozirgi klandan chiqing", show_alert=True)
            return
        cid = int(parts[2])
        clan = await db.get_clan(cid)
        if not clan or len(await db.clan_members(cid)) >= 20:
            await c.answer("Klan topilmadi yoki to'la", show_alert=True)
            return
        await db.set_user(uid, clan_id=cid)
        await c.answer(f"✅ {clan.name} klaniga qo'shildingiz!", show_alert=True)
        text, kb = await clan_view(uid)
        await c.message.edit_text(text, reply_markup=kb)
    elif act == "leave":
        await db.set_user(uid, clan_id=None)
        await c.message.edit_text("🚪 Klandan chiqdingiz.")
    elif act == "del":
        u = await db.get_user(uid)
        clan = await db.get_clan(u.clan_id) if u.clan_id else None
        if clan and clan.owner_id == uid:
            await db.delete_clan(clan.id)
            await c.message.edit_text("🗑 Klan tarqatildi.")
    await c.answer()


@router.message(Command("cancel"))
async def cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Bekor qilindi.", reply_markup=K.main_menu())


@router.message(ClanForm.name, F.text)
async def clan_name(m: Message, state: FSMContext):
    raw = m.text.strip()
    emoji = "🛡"
    if raw and not raw[0].isalnum():
        emoji, raw = raw[0], raw[1:].strip()
    if not 3 <= len(raw) <= 20:
        await m.answer("Nom 3–20 belgi bo'lishi kerak. Qaytadan yozing:")
        return
    if not await db.spend(m.from_user.id, money=CLAN_PRICE):
        await state.clear()
        await m.answer("❌ Pul yetarli emas.")
        return
    clan = await db.create_clan(m.from_user.id, raw, emoji)
    await state.clear()
    if not clan:
        await db.add_user(m.from_user.id, money=CLAN_PRICE)
        await m.answer("❌ Bunday nomli klan bor. Boshqa nom tanlang: /clan")
        return
    await m.answer(f"🎉 {emoji} <b>{esc(raw)}</b> klani yaratildi! Do'stlaringizni chaqiring: /clan")


@router.message(Command("k"))
async def clan_chat(m: Message, command: CommandObject, bot: Bot):
    u = await db.get_user(m.from_user.id)
    if not u or not u.clan_id:
        await m.answer("Siz hech qaysi klanda emassiz. /clan")
        return
    text = (command.args or "").strip()
    if not text:
        await m.answer("Foydalanish: <code>/k xabaringiz</code>")
        return
    clan = await db.get_clan(u.clan_id)
    sent = 0
    for x in await db.clan_members(u.clan_id):
        if x.id == u.id:
            continue
        try:
            await bot.send_message(x.id, f"🏰 {clan.emoji} <b>{esc(u.name)}</b>: {esc(text[:500])}")
            sent += 1
        except Exception:  # noqa: BLE001
            pass
    await m.answer(f"✅ Klan a'zolariga yuborildi ({sent})")
