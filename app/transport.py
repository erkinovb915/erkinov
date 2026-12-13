"""Guruh o'yinlari uchun Telegram transporti: dvigatel xabarlarini guruhga va shaxsiy chatlarga yuboradi."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from . import keyboards as K
from . import texts as T
from .config import WEBAPP_URL
from .game.engine import BaseTransport, Game, Player, esc
from .game.roles import MAFIA

log = logging.getLogger(__name__)

NEWBIE_NIGHT = {
    "kill": "💡 Mafiya kechasi bitta odamni tanlaydi. Komissar yoki Doktorga o'xshaganni tanlash foydali.",
    "kom": "💡 Bilmasangiz, avval 🔍 Tekshirish ni tanlang — u kimligini bilib olasiz.",
    "heal": "💡 Kimni mafiya o'ldirishi mumkin deb o'ylasangiz, o'shani davolang.",
    "block": "💡 Tanlagan odamingiz bu kecha hech narsa qila olmaydi.",
    "protect": "💡 Komissar tekshirsa, himoyangizdagi mafiya «Tinch aholi» bo'lib ko'rinadi.",
    "visit": "💡 Ertalab o'sha odamga kechasi kim kelganini bilib olasiz.",
    "mkill": "💡 Siz yolg'izsiz: hammani birma-bir yo'q qilish — sizning yo'lingiz.",
    "spy": "💡 Komissar yoki Doktorni topsangiz, mafiya ularni birinchi yo'q qiladi.",
    "steal": "💡 Tanlagan odamingiz bu kecha hech narsa qila olmaydi.",
    "rob": "💡 Mafiya tanlagan odamdan boshqasini tanlang.",
    "guard": "💡 Eng muhim deb o'ylagan odamingizni qo'riqlang.",
    "track": "💡 Ertalab u qaysi uyga borganini bilasiz — qotilni topishga yordam beradi.",
    "snipe": "💡 O'q bitta! Aniq bilmasangiz, tanlamay turing — keyingi kechalarda ham otish mumkin.",
    "trap": "💡 Mafiya kimga kelishi mumkin bo'lsa, o'sha uyni poylang.",
    "gift": "💡 Qutini shaharga foydali odamga bering.",
}
NEWBIE_VOTE = ("💡 Kim mafiya deb o'ylasangiz, o'shani bosing. Bilmasangiz — «O'tkazib yuborish». "
               "Keyin guruhda 👍/👎 bilan tasdiqlanadi.")


class TelegramTransport(BaseTransport):
    def __init__(self, bot: Bot):
        self.bot = bot

    async def _dm(self, uid: int, text: str, kb=None):
        if uid <= 0:
            return None
        try:
            return await self.bot.send_message(uid, text, reply_markup=kb, disable_web_page_preview=True)
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            log.info("DM yuborilmadi %s: %s", uid, e)
            return None

    async def announce(self, game: Game, text: str, button=None, image=None):
        kb = K.to_bot_kb() if button == "bot" else None
        try:
            if image and WEBAPP_URL and len(text) <= 1000:
                try:
                    await self.bot.send_photo(game.chat_id, photo=f"{WEBAPP_URL}/static/img/{image}.jpg",
                                              caption=text, reply_markup=kb)
                    return
                except TelegramBadRequest as e:  # rasm yuklanmasa — oddiy matn
                    log.info("Rasm yuborilmadi (%s): %s", image, e)
            await self.bot.send_message(game.chat_id, text, reply_markup=kb, disable_web_page_preview=True)
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            log.warning("Guruhga yozib bo'lmadi %s: %s", game.chat_id, e)
            if isinstance(e, TelegramForbiddenError):
                game.stop()

    async def private(self, game: Game, player: Player, text: str):
        await self._dm(player.uid, text)

    async def ask_action(self, game: Game, p: Player):
        action = p.r.action
        text = T.NIGHT_PROMPTS.get(action, "Harakatni tanlang:")
        text = f"🌙 <b>{game.round}-tun</b> • {esc(game.title)}\n\n" + text
        if p.newbie and action in NEWBIE_NIGHT:
            text += "\n\n" + NEWBIE_NIGHT[action]
        if action == "kom":
            await self._dm(p.uid, text, K.kom_kb(game.id))
            return
        kind = game.allowed_kinds(p)[0]
        targets = game.targets(p, kind)
        if not targets:
            return
        await self._dm(p.uid, text, K.targets_kb(game.id, kind, targets))

    async def ask_vote(self, game: Game, p: Player):
        targets = [x for x in game.alive() if x.uid != p.uid]
        text = f"🗳 <b>{game.round}-kun ovozi</b> • {esc(game.title)}\n\nKim aybdor? Kimni osamiz?"
        if p.newbie:
            text += "\n\n" + NEWBIE_VOTE
        await self._dm(p.uid, text, K.vote_kb(game.id, targets))

    async def vote_cast(self, game: Game, p: Player, target):
        if target:
            line = f"🗳 {p.link} → {target.link}"
        else:
            line = f"⏭ {p.link} ovoz bermaslikni tanladi"
        try:
            await self.bot.send_message(game.chat_id, line, disable_notification=True)
        except TelegramBadRequest:
            pass

    async def ask_confirm(self, game: Game):
        cand = game.get(game.candidate)
        if not cand:
            return
        try:
            m = await self.bot.send_message(
                game.chat_id, f"⚖️ {cand.link} ni osamizmi? Faqat tirik o'yinchilar ovoz beradi.",
                reply_markup=K.confirm_kb(game.id, 0, 0))
            game.confirm_msg_id = m.message_id
        except TelegramBadRequest:
            pass

    async def confirm_update(self, game: Game):
        if not game.confirm_msg_id:
            return
        yes = sum(1 for v in game.confirms.values() if v)
        no = sum(1 for v in game.confirms.values() if not v)
        try:
            await self.bot.edit_message_reply_markup(chat_id=game.chat_id, message_id=game.confirm_msg_id,
                                                     reply_markup=K.confirm_kb(game.id, yes, no))
        except TelegramBadRequest:
            pass

    async def chat_relay(self, game: Game, msg: dict):
        sender = game.get(msg["uid"])
        if not sender:
            return
        if msg["ch"] == "mafia":
            to = [p for p in game.alive() if p.team == MAFIA and p is not sender]
            head = f"🤵 <b>{esc(sender.name)}</b> ({sender.r.name}):"
        elif msg["ch"] == "party":
            to = [p for p in game.allies(sender) if p.alive]
            head = f"👥 <b>{esc(sender.name)}</b> (jamoa):"
        else:
            return  # guruh o'yinida umumiy suhbat guruhning o'zida bo'ladi
        for p in to:
            await self._dm(p.uid, f"{head} {esc(msg['text'])}")

    async def finished(self, game: Game):
        for p in game.humans():
            reward = game.rewards.get(p.uid)
            if reward:
                extra = ""
                if p.newbie:
                    extra = "\n\n🎓 Zo'r! Yana bir necha o'yindan keyin hammasini yaxshi bilib olasiz. Qoidalar: /rules"
                await self._dm(p.uid, f"🏁 O'yin tugadi • {esc(game.title)}\n{reward}{extra}")
