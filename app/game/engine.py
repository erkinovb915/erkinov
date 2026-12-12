"""Mafia o'yin dvigateli. Guruh o'yini ham, mini ilova xonalari ham shu yerda ishlaydi.

Dvigatel Telegramni bilmaydi: hamma xabarlar `transport` orqali chiqadi.
"""
from __future__ import annotations

import asyncio
import html
import logging
import random
import time
import uuid
from collections import Counter
from dataclasses import dataclass

from . import ai
from .roles import ACTION_KINDS, MAFIA, ROLES, SOLO, TOWN, distribute

log = logging.getLogger(__name__)


def esc(s) -> str:
    return html.escape(str(s), quote=False)


@dataclass
class GameSettings:
    reg: int = 90
    night: int = 45
    day: int = 60
    vote: int = 40
    confirm: int = 25
    items: bool = True
    silence: bool = True
    min_players: int = 4
    max_players: int = 30
    afk_limit: int = 3


class Player:
    def __init__(self, uid: int, name: str, ai: bool = False):
        self.uid = uid
        self.name = name[:32] or "O'yinchi"
        self.ai = ai
        self.role: str = "civ"
        self.alive = True
        self.shield = 0
        self.docs = 0
        self.self_heal_used = False
        self.missed = 0
        self.death: str | None = None
        self.party: str | None = None  # jamoaviy rejimda do'stlar guruhi
        self.newbie = False  # yangi o'yinchi — qo'shimcha maslahatlar oladi

    @property
    def r(self):
        return ROLES[self.role]

    @property
    def team(self) -> str:
        return self.r.team

    @property
    def link(self) -> str:
        if self.uid > 0:
            return f'<a href="tg://user?id={self.uid}">{esc(self.name)}</a>'
        return f"<b>{esc(self.name)}</b>"


class BaseTransport:
    """Hech narsa yubormaydigan transport (mini ilova o'yinlari uchun)."""

    async def announce(self, game, text, button=None): ...
    async def private(self, game, player, text): ...
    async def ask_action(self, game, player): ...
    async def ask_vote(self, game, player): ...
    async def vote_cast(self, game, player, target): ...
    async def ask_confirm(self, game): ...
    async def confirm_update(self, game): ...
    async def chat_relay(self, game, msg): ...
    async def finished(self, game): ...


DEATH_TEXT = {
    "mafia": "🔫 mafiya tomonidan o'ldirildi",
    "maniac": "🔪 Manyak qurboni bo'ldi",
    "kom": "🕵️ Komissar o'qidan halok bo'ldi",
    "kami": "💣 Kamikadze bilan birga portladi",
    "afk": "😴 harakatsizligi uchun o'yindan chiqarildi",
    "left": "🚪 o'yindan chiqib ketdi",
    "lynch": "⚖️ shahar qarori bilan osildi",
}

WIN_TITLE = {
    TOWN: "🏙 <b>Tinch aholi g'alaba qozondi!</b>",
    MAFIA: "🤵 <b>Mafiya g'alaba qozondi!</b>",
    "maniac": "🔪 <b>Manyak yolg'iz g'alaba qozondi!</b>",
    None: "🤝 <b>Durang!</b>",
}


class Game:
    MAX_ROUNDS = 40

    def __init__(self, mode: str, settings: GameSettings, transport: BaseTransport | None = None,
                 chat_id: int | None = None, title: str = ""):
        self.id = uuid.uuid4().hex[:8]
        self.mode = mode  # group | room | practice
        self.s = settings
        self.t = transport or BaseTransport()
        self.chat_id = chat_id
        self.title = title
        self.players: dict[int, Player] = {}
        self.phase = "lobby"  # lobby, night, day, vote, confirm, end
        self.round = 0
        self.deadline = 0.0
        self.actions: dict[int, tuple[str, int]] = {}
        self.votes: dict[int, int] = {}
        self.confirms: dict[int, bool] = {}
        self.candidate: int | None = None
        self.last_words: set[int] = set()
        self.log: list[dict] = []
        self.chat: list[dict] = []
        self._chat_id = 0
        self.over = False
        self.stopped = False
        self.winner = None
        self.winners: set[int] = set()
        self.jester_won: set[int] = set()
        self.checked: set[int] = set()
        self.used_items: dict[int, dict[str, int]] = {}
        self.rewards: dict[int, str] = {}
        self.ai_mem: dict[int, set[int]] = {}
        self.accused: list[int] = []
        self.claimed_kom: set[int] = set()
        self.task: asyncio.Task | None = None
        self.on_finish = None  # async callback(game)
        self.created = time.time()
        self._evt: asyncio.Event | None = None
        self._bg: set[asyncio.Task] = set()
        # guruh uchun
        self.reg_msg_id: int | None = None
        self.reg_deadline = 0.0
        self.reg_task: asyncio.Task | None = None
        self.starter_id: int | None = None
        self.confirm_msg_id: int | None = None
        # jamoaviy rejim: bir party a'zolari doim bir tomonda
        self.team_mode = False

    # ------------------------------------------------------------ yordamchilar
    def add_player(self, uid: int, name: str, ai_player: bool = False) -> bool:
        if self.phase != "lobby" or uid in self.players or len(self.players) >= self.s.max_players:
            return False
        self.players[uid] = Player(uid, name, ai_player)
        return True

    def remove_player(self, uid: int) -> bool:
        if self.phase == "lobby" and uid in self.players:
            del self.players[uid]
            return True
        return False

    def get(self, uid) -> Player | None:
        return self.players.get(uid)

    def alive(self) -> list[Player]:
        return [p for p in self.players.values() if p.alive]

    def humans(self) -> list[Player]:
        return [p for p in self.players.values() if not p.ai]

    def mafia_alive(self) -> list[Player]:
        return [p for p in self.alive() if p.team == MAFIA]

    def composition(self) -> list[tuple[str, int]]:
        c = Counter(p.role for p in self.players.values())
        order = list(ROLES.keys())
        return sorted(c.items(), key=lambda kv: order.index(kv[0]))

    def composition_text(self) -> str:
        return ", ".join(f"{ROLES[r].emoji} {ROLES[r].name}" + (f" ×{n}" if n > 1 else "")
                         for r, n in self.composition())

    def alive_list_text(self) -> str:
        return "\n".join(f"{i}. {p.link}" for i, p in enumerate(self.alive(), 1))

    def allowed_kinds(self, p: Player) -> list[str]:
        if not p.alive or not p.r.action:
            return []
        return ACTION_KINDS[p.r.action]

    def targets(self, p: Player, kind: str) -> list[Player]:
        alive = self.alive()
        others = [x for x in alive if x.uid != p.uid]
        if kind == "kill":
            return [x for x in others if x.team != MAFIA]
        if kind == "heal":
            return others + ([p] if not p.self_heal_used else [])
        if kind == "protect":
            return [x for x in alive if x.team == MAFIA]
        if kind == "check":
            fresh = [x for x in others if x.uid not in self.checked]
            return fresh or others
        return others

    def actors(self) -> list[Player]:
        return [p for p in self.alive() if self.allowed_kinds(p)]

    def no_humans_alive(self) -> bool:
        return not any(not p.ai and p.alive for p in self.players.values())

    async def _safe(self, coro):
        try:
            return await coro
        except Exception:  # noqa: BLE001
            log.exception("transport xatosi")

    def _log(self, text: str, to: list[int] | None):
        self.log.append({"t": time.time(), "text": text, "to": to})
        if len(self.log) > 400:
            self.log = self.log[-300:]

    async def say(self, text: str, button: str | None = None):
        self._log(text, None)
        await self._safe(self.t.announce(self, text, button))

    async def tell(self, p: Player, text: str):
        self._log(text, [p.uid])
        if not p.ai:
            await self._safe(self.t.private(self, p, text))

    def _poke(self):
        if self._evt:
            self._evt.set()

    async def _wait(self, seconds: int, done) -> None:
        if self.mode != "group" and self.no_humans_alive():
            seconds = min(seconds, 4)
        self.deadline = time.time() + seconds
        self._evt = asyncio.Event()
        while not self.stopped:
            if done():
                await asyncio.sleep(1.2)
                break
            rem = self.deadline - time.time()
            if rem <= 0:
                break
            self._evt.clear()
            try:
                await asyncio.wait_for(self._evt.wait(), timeout=rem)
            except asyncio.TimeoutError:
                break

    def _later(self, fn, lo: float = 1.5, hi: float = 6.0):
        async def runner():
            await asyncio.sleep(random.uniform(lo, hi))
            if not self.stopped and not self.over:
                try:
                    await fn()
                except Exception:  # noqa: BLE001
                    log.exception("AI xatosi")
        task = asyncio.create_task(runner())
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)

    # ------------------------------------------------------------ ishga tushirish
    def start(self):
        self.task = asyncio.create_task(self._run())

    def stop(self):
        self.stopped = True
        self.over = True
        self.phase = "end"
        for t in list(self._bg):
            t.cancel()
        if self.reg_task and not self.reg_task.done():
            self.reg_task.cancel()
        if self.task and not self.task.done():
            self.task.cancel()
        self._poke()

    async def _run(self):
        try:
            await self._assign()
            while not self.over:
                await self._night()
                if self.over:
                    break
                await self._day()
                if self.over:
                    break
                if self.round >= self.MAX_ROUNDS:
                    await self._finish(None)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("O'yin xatosi")
            if not self.over:
                await self._finish(None)

    def allies(self, p: Player) -> list[Player]:
        """Jamoaviy rejimda bir partydagi do'stlar."""
        if not self.team_mode or not p.party:
            return []
        return [x for x in self.players.values() if x.party == p.party and x is not p]

    def _deal_roles(self):
        roles = distribute(len(self.players))
        players = list(self.players.values())
        if not self.team_mode or not any(p.party for p in players):
            random.shuffle(roles)
            for p, r in zip(players, roles):
                p.role = r
            return
        mafia_roles = [r for r in roles if ROLES[r].team == MAFIA]
        solo_roles = [r for r in roles if ROLES[r].team == SOLO]
        town_roles = [r for r in roles if ROLES[r].team == TOWN]
        # birliklar: partylar va yakka o'yinchilar
        units: dict[str, list[Player]] = {}
        for p in players:
            units.setdefault(p.party or f"solo:{p.uid}", []).append(p)
        unit_list = list(units.values())
        random.shuffle(unit_list)
        need = len(mafia_roles)
        mafia_side: list[Player] = []
        for u in unit_list:
            if 0 < len(u) <= need - len(mafia_side):
                mafia_side.extend(u)
            if len(mafia_side) == need:
                break
        if len(mafia_side) < need:  # partylar juda katta — zarurat bo'lsa ajratamiz
            rest = [p for p in players if p not in mafia_side]
            random.shuffle(rest)
            mafia_side += rest[: need - len(mafia_side)]
        others = [p for p in players if p not in mafia_side]
        singles = [p for p in others if not p.party]
        random.shuffle(singles)
        solo_side = singles[: len(solo_roles)]
        if len(solo_side) < len(solo_roles):  # yakka o'yinchi yetmasa — solo rol tinch aholiga aylanadi
            town_roles += ["civ"] * (len(solo_roles) - len(solo_side))
            solo_roles = solo_roles[: len(solo_side)]
        town_side = [p for p in others if p not in solo_side]
        for side, rs in ((mafia_side, mafia_roles), (solo_side, solo_roles), (town_side, town_roles)):
            random.shuffle(rs)
            for p, r in zip(side, rs):
                p.role = r

    async def _assign(self):
        self._deal_roles()
        await self.say(
            f"🎭 <b>O'yin boshlandi!</b> O'yinchilar: {len(self.players)}\n\n"
            f"Bu o'yindagi rollar:\n{self.composition_text()}\n\n"
            "Har kim o'z rolini shaxsiy xabarda oldi. Rolingizni hech kimga aytmang! 🤫"
        )
        mafia = [p for p in self.players.values() if p.team == MAFIA]
        for p in self.players.values():
            text = f"{p.r.emoji} Sizning rolingiz: <b>{p.r.name}</b>\n\n{p.r.desc}\n\n💡 {p.r.tip}"
            if p.team == MAFIA and len(mafia) > 1:
                mates = "\n".join(f"• {m.r.emoji} {esc(m.name)} — {m.r.name}" for m in mafia if m is not p)
                text += f"\n\n🤝 Sizning mafiya jamoangiz:\n{mates}\nKechasi botga yozgan xabaringiz ularga boradi."
            allies = self.allies(p)
            if allies:
                names = ", ".join(esc(a.name) for a in allies)
                text += (f"\n\n👥 <b>Jamoangiz:</b> {names}\nUlar siz bilan <b>bir tomonda</b> "
                         "(rollari sizga ko'rinmaydi). Botga yozgan xabaringiz ularga boradi.")
            if p.newbie:
                text += ("\n\n🎓 <b>Yangi o'yinchi uchun:</b> tunda harakatingiz bo'lsa, bot tugmalar yuboradi — "
                         "faqat odamni tanlaysiz. Kunduzi hamma bilan gaplashib, keyin ovoz berasiz.")
            await self.tell(p, text)
        await asyncio.sleep(2 if self.mode == "group" else 1)

    # ------------------------------------------------------------ tun
    async def _night(self):
        self.round += 1
        self.phase = "night"
        self.actions = {}
        kom_alive = any(p.role == "kom" for p in self.alive())
        if not kom_alive:
            for p in self.alive():
                if p.role == "serj":
                    p.role = "kom"
                    await self.tell(p, "🕵️ Komissar halok bo'ldi. Endi <b>siz Komissarsiz</b>! Har kechasi tekshirish yoki otish mumkin.")
                    break
        await self.say(
            f"🌙 <b>{self.round}-tun</b>\nShahar uyquga ketdi... Faqat maxsus rollar uyg'oq.\n"
            "Rollar botdagi tugmalar orqali harakat qilsin. ⏳ " + f"{self.s.night} soniya",
            button="bot",
        )
        actors = self.actors()
        for p in actors:
            if p.ai:
                self._later(lambda p=p: self._ai_night(p))
            else:
                await self._safe(self.t.ask_action(self, p))
        await self._wait(self.s.night, lambda: all(a.uid in self.actions for a in actors if a.alive))
        if self.stopped:
            return
        await self._resolve_night(actors)

    async def _ai_night(self, p: Player):
        if self.phase != "night" or not p.alive:
            return
        choice = ai.pick_night(self, p)
        if choice:
            await self.submit_action(p.uid, choice[0], choice[1])
            if choice[0] == "kill" and len(self.mafia_alive()) > 1 and random.random() < 0.6:
                t = self.players.get(choice[1])
                await self.post_chat(p.uid, ai.mafia_phrase(self, p, t.name if t else ""))

    async def submit_action(self, uid: int, kind: str, target: int) -> tuple[bool, str]:
        if self.phase != "night":
            return False, "Hozir tun emas"
        p = self.get(uid)
        if not p or not p.alive:
            return False, "Siz bu o'yinda tirik emassiz"
        if kind not in self.allowed_kinds(p):
            return False, "Bu harakat sizning rolingizda yo'q"
        t = self.players.get(target)
        if not t or t not in self.targets(p, kind):
            return False, "Bu o'yinchini tanlab bo'lmaydi"
        self.actions[uid] = (kind, target)
        p.missed = 0
        if kind == "kill":
            for m in self.mafia_alive():
                if m is not p:
                    await self.tell(m, f"🔫 {p.r.emoji} {esc(p.name)} tanlovi: <b>{esc(t.name)}</b>")
        self._poke()
        from .roles import KIND_TEXT
        return True, f"{KIND_TEXT[kind][0]} Tanlandi: {t.name}"

    async def _resolve_night(self, actors: list[Player]):
        acts = {u: a for u, a in self.actions.items() if self.players[u].alive}
        # 1) Ma'shuqa band qiladi
        blocked = {t for u, (k, t) in acts.items() if k == "block"}
        for b in blocked:
            bp = self.players[b]
            if b in acts:
                await self.tell(bp, "💃 Kechasi sizga Ma'shuqa keldi... Bu tun hech narsa qila olmadingiz.")
        acts = {u: a for u, a in acts.items() if u not in blocked or a[0] == "block"}

        heal = next((t for u, (k, t) in acts.items() if k == "heal"), None)
        for u, (k, t) in acts.items():
            if k == "heal" and t == u:
                self.players[u].self_heal_used = True
        protect = next((t for u, (k, t) in acts.items() if k == "protect"), None)

        kills: list[tuple[int, str, int]] = []
        # mafiya: Don oxirgi so'zni aytadi
        mafia_acts = [(u, t) for u, (k, t) in acts.items() if k == "kill"]
        if mafia_acts:
            don = next(((u, t) for u, t in mafia_acts if self.players[u].role == "don"), None)
            if don:
                killer, target = don
            else:
                cnt = Counter(t for _, t in mafia_acts).most_common()
                top = [t for t, c in cnt if c == cnt[0][1]]
                target = random.choice(top)
                killer = next(u for u, t in mafia_acts if t == target)
            kills.append((target, "mafia", killer))
        for u, (k, t) in acts.items():
            if k == "mkill":
                kills.append((t, "maniac", u))
            elif k == "shoot":
                kills.append((t, "kom", u))

        deaths: dict[int, str] = {}
        saved_by_doc = False
        for target, src, killer in kills:
            tp = self.players[target]
            if not tp.alive or target in deaths:
                continue
            if heal == target:
                saved_by_doc = True
                await self.tell(tp, "👨‍⚕️ Kechasi sizga hujum bo'ldi, lekin Doktor sizni qutqarib qoldi!")
                continue
            if self.s.items and tp.shield > 0:
                tp.shield -= 1
                self.used_items.setdefault(tp.uid, {}).setdefault("shield", 0)
                self.used_items[tp.uid]["shield"] += 1
                await self.tell(tp, "🛡 Kechasi sizga hujum bo'ldi, lekin Himoya sizni saqlab qoldi! (1 dona sarflandi)")
                continue
            if tp.role == "lucky" and random.random() < 0.5:
                await self.tell(tp, "🍀 Kechasi sizga hujum bo'ldi, lekin omadingiz keldi — tirik qoldingiz!")
                continue
            deaths[target] = src
            if tp.role == "kami" and killer in self.players and self.players[killer].alive and killer not in deaths:
                deaths[killer] = "kami"

        # Komissar tekshiruvi
        for u, (k, t) in acts.items():
            if k != "check":
                continue
            self.checked.add(t)
            tp = self.players[t]
            hidden = False
            if tp.team == MAFIA and protect == t:
                hidden = True
            elif tp.team == MAFIA and self.s.items and tp.docs > 0:
                tp.docs -= 1
                self.used_items.setdefault(tp.uid, {}).setdefault("docs", 0)
                self.used_items[tp.uid]["docs"] += 1
                await self.tell(tp, "📁 Komissar sizni tekshirdi, lekin soxta Hujjat sizni qutqardi! (1 dona sarflandi)")
                hidden = True
            shown = ROLES["civ"] if hidden else tp.r
            res = f"🔍 Tekshiruv natijasi: {esc(tp.name)} — <b>{shown.emoji} {shown.name}</b>"
            kom = self.players[u]
            await self.tell(kom, res)
            for s in self.alive():
                if s.role == "serj":
                    await self.tell(s, f"👮 Komissar xabari: {res}")
            if kom.ai and shown.team == MAFIA:
                self.ai_mem.setdefault(kom.uid, set()).add(t)

        # Daydi
        for u, (k, t) in acts.items():
            if k != "visit":
                continue
            visitors = [self.players[v] for v, (kk, tt) in acts.items() if tt == t and v != u]
            tname = esc(self.players[t].name)
            if visitors:
                names = ", ".join(esc(v.name) for v in visitors)
                await self.tell(self.players[u], f"🧙 Siz {tname}ning uyi yonida tunadingiz. Kechasi unga kelganlar: <b>{names}</b>")
            else:
                await self.tell(self.players[u], f"🧙 Siz {tname}ning uyi yonida tunadingiz. Kechasi unga hech kim kelmadi.")

        # Harakatsizlar
        for p in actors:
            if p.alive and p.uid not in self.actions and not p.ai:
                p.missed += 1
                if p.missed >= self.s.afk_limit and p.uid not in deaths:
                    deaths[p.uid] = "afk"

        self.last_words = set()
        lines = []
        for uid, src in deaths.items():
            p = self.players[uid]
            p.alive = False
            p.death = src
            lines.append(f"💀 {p.link} ({p.r.emoji} {p.r.name}) — {DEATH_TEXT[src]}")
            if not p.ai and src != "afk":
                self.last_words.add(uid)
                await self.tell(p, "💀 Siz o'ldingiz. Hozir botga <b>bitta so'nggi so'z</b> yozishingiz mumkin — u hammaga ko'rsatiladi. Keyin o'yinni jim kuzating.")
        if lines:
            text = "☀️ <b>Tong otdi.</b> Bu kecha:\n" + "\n".join(lines)
        else:
            text = "☀️ <b>Tong otdi.</b> Bu kecha hech kim o'lmadi! 🙌"
        if saved_by_doc:
            text += "\n👨‍⚕️ Doktor kimnidir o'limdan qutqarib qoldi."
        await self.say(text)
        await self._check_win()

    # ------------------------------------------------------------ kun
    async def _day(self):
        self.phase = "day"
        alive = self.alive()
        await self.say(
            f"🏙 <b>{self.round}-kun</b>\nTirik o'yinchilar ({len(alive)}):\n{self.alive_list_text()}\n\n"
            f"💬 Muhokama: {self.s.day} soniya. Kim mafiya ekanini aniqlang!"
        )
        for p in alive:
            if p.ai and random.random() < 0.7:
                self._later(lambda p=p: self._ai_talk(p), 2, max(3, self.s.day - 5))
        await self._wait(self.s.day, lambda: False)
        if self.stopped:
            return
        self.last_words = set()

        # ovoz berish
        self.phase = "vote"
        self.votes = {}
        alive = self.alive()
        await self.say(f"🗳 <b>Ovoz berish!</b> Kimni osamiz? Botdagi tugmalar orqali ovoz bering. ⏳ {self.s.vote} soniya",
                       button="bot")
        for p in alive:
            if p.ai:
                self._later(lambda p=p: self._ai_vote(p), 2, min(12, self.s.vote - 3))
            else:
                await self._safe(self.t.ask_vote(self, p))
        await self._wait(self.s.vote, lambda: all(p.uid in self.votes for p in self.alive()))
        if self.stopped:
            return
        for p in self.alive():
            if p.uid not in self.votes and not p.ai:
                p.missed += 1
        cnt = Counter(v for v in self.votes.values() if v and v in self.players and self.players[v].alive)
        if not cnt:
            await self.say("🤷 Hech kim ovoz bermadi. Bugun hech kim osilmaydi.")
            await self._afk_check()
            return
        top = cnt.most_common()
        summary = "\n".join(f"• {esc(self.players[u].name)} — {c} ovoz" for u, c in top)
        if len(top) > 1 and top[0][1] == top[1][1]:
            await self.say(f"📊 Ovozlar:\n{summary}\n\n⚖️ Ovozlar teng bo'ldi. Bugun hech kim osilmaydi.")
            await self._afk_check()
            return
        cand = self.players[top[0][0]]
        self.candidate = cand.uid
        self.confirms = {}
        self.phase = "confirm"
        await self.say(f"📊 Ovozlar:\n{summary}\n\n❓ {cand.link} ni osamizmi? 👍 yoki 👎 ⏳ {self.s.confirm} soniya")
        await self._safe(self.t.ask_confirm(self))
        voters = [p for p in self.alive() if p.uid != cand.uid]
        for p in voters:
            if p.ai:
                self._later(lambda p=p: self._ai_confirm(p), 1.5, min(8, self.s.confirm - 2))
        await self._wait(self.s.confirm, lambda: all(p.uid in self.confirms for p in self.alive() if p.uid != cand.uid))
        if self.stopped:
            return
        yes = sum(1 for v in self.confirms.values() if v)
        no = sum(1 for v in self.confirms.values() if not v)
        self.candidate = None
        if yes > no and cand.alive:
            cand.alive = False
            cand.death = "lynch"
            text = f"⚖️ 👍 {yes} | 👎 {no}\n{cand.link} osildi. U <b>{cand.r.emoji} {cand.r.name}</b> edi."
            if cand.role == "jester":
                self.jester_won.add(cand.uid)
                text += "\n🤡 Masxaraboz aynan shuni xohlagan edi — u alohida g'alaba qozondi!"
            await self.say(text)
            if not cand.ai:
                await self.tell(cand, "⚖️ Sizni osishdi. O'yinni jim kuzatishingiz mumkin.")
        else:
            await self.say(f"🙅 👍 {yes} | 👎 {no}\n{cand.link} omon qoldi.")
        await self._afk_check()

    async def _afk_check(self):
        gone = [p for p in self.alive() if not p.ai and p.missed >= self.s.afk_limit]
        for p in gone:
            p.alive = False
            p.death = "afk"
            await self.say(f"😴 {p.link} ({p.r.emoji} {p.r.name}) {DEATH_TEXT['afk']}.")
        await self._check_win()

    async def _ai_talk(self, p: Player):
        if self.phase == "day" and p.alive:
            text = ai.day_phrase(self, p)
            if text:
                await self.post_chat(p.uid, text)

    async def _ai_vote(self, p: Player):
        if self.phase == "vote" and p.alive:
            await self.submit_vote(p.uid, ai.pick_vote(self, p))

    async def _ai_confirm(self, p: Player):
        if self.phase == "confirm" and p.alive:
            await self.submit_confirm(p.uid, ai.pick_confirm(self, p))

    async def submit_vote(self, uid: int, target: int) -> tuple[bool, str]:
        if self.phase != "vote":
            return False, "Hozir ovoz berish vaqti emas"
        p = self.get(uid)
        if not p or not p.alive:
            return False, "Siz tirik emassiz"
        if target:
            t = self.get(target)
            if not t or not t.alive or t.uid == uid:
                return False, "Bu o'yinchiga ovoz berib bo'lmaydi"
        changed = uid in self.votes
        self.votes[uid] = target
        p.missed = 0
        await self._safe(self.t.vote_cast(self, p, self.get(target) if target else None))
        self._poke()
        if not target:
            return True, "⏭ Ovoz bermaslikni tanladingiz"
        return True, ("🔁 Ovoz o'zgartirildi: " if changed else "🗳 Ovozingiz: ") + self.players[target].name

    async def submit_confirm(self, uid: int, yes: bool) -> tuple[bool, str]:
        if self.phase != "confirm":
            return False, "Hozir tasdiqlash vaqti emas"
        p = self.get(uid)
        if not p or not p.alive:
            return False, "Faqat tirik o'yinchilar ovoz beradi"
        if uid == self.candidate:
            return False, "O'zingiz uchun ovoz bera olmaysiz"
        self.confirms[uid] = yes
        p.missed = 0
        await self._safe(self.t.confirm_update(self))
        self._poke()
        return True, "👍 Rozi" if yes else "👎 Qarshi"

    # ------------------------------------------------------------ chat
    def chat_channel(self, uid: int) -> str | None:
        p = self.get(uid)
        if self.over or self.phase == "lobby":
            return "all"
        if not p:
            return None
        if not p.alive:
            return "dead"
        if self.phase == "night":
            if p.team == MAFIA:
                return "mafia"
            return "party" if any(a.alive for a in self.allies(p)) else None
        return "all"

    async def post_chat(self, uid: int, text: str, channel: str | None = None) -> tuple[bool, str]:
        """channel=None — avtomatik; 'party' — faqat jamoadoshlarga; 'mafia' — mafiyaga."""
        text = (text or "").strip()[:300]
        if not text:
            return False, "Bo'sh xabar"
        if uid in self.last_words:
            self.last_words.discard(uid)
            p = self.players[uid]
            await self.say(f"💬 {p.link}ning so'nggi so'zi:\n<i>«{esc(text)}»</i>")
            return True, "So'nggi so'zingiz e'lon qilindi"
        p = self.get(uid)
        ch = self.chat_channel(uid)
        if channel == "party" and p and p.alive and self.allies(p) and not self.over:
            ch = "party"
        elif channel == "mafia" and p and p.alive and p.team == MAFIA and not self.over:
            ch = "mafia"
        if ch is None:
            return False, "Kechasi faqat mafiya gaplasha oladi 🤫"
        self._chat_id += 1
        msg = {"id": self._chat_id, "uid": uid, "name": p.name if p else "?", "text": text, "ch": ch, "t": time.time(),
               "party": p.party if p else None}
        self.chat.append(msg)
        if len(self.chat) > 400:
            self.chat = self.chat[-300:]
        await self._safe(self.t.chat_relay(self, msg))
        return True, "ok"

    def visible_chat(self, uid: int) -> list[dict]:
        p = self.get(uid)
        res = []
        for m in self.chat:
            if m["ch"] == "all" or self.over:
                res.append(m)
            elif m["ch"] == "mafia" and p and (p.team == MAFIA or not p.alive):
                res.append(m)
            elif m["ch"] == "dead" and p and not p.alive:
                res.append(m)
            elif m["ch"] == "party" and p and p.party and m.get("party") == p.party:
                res.append(m)
        return res[-120:]

    def leave(self, uid: int):
        p = self.get(uid)
        if not p:
            return
        if self.phase == "lobby":
            self.remove_player(uid)
            return
        if p.alive and not self.over:
            p.alive = False
            p.death = "left"
            self._later(lambda: self.say(f"🚪 {p.link} ({p.r.emoji} {p.r.name}) o'yindan chiqib ketdi."), 0, 0.1)
            self._later(self._check_win, 0.2, 0.3)
            self._poke()

    # ------------------------------------------------------------ yakun
    async def _check_win(self):
        if self.over:
            return
        alive = self.alive()
        n = len(alive)
        m = sum(1 for p in alive if p.team == MAFIA)
        k = sum(1 for p in alive if p.role == "maniac")
        winner = "none"
        if n == 0:
            winner = None
        elif m == 0 and k == 0:
            winner = TOWN
        elif k >= 1 and m == 0 and n <= 2:
            winner = "maniac"
        elif m > 0 and k == 0 and m >= n - m:
            winner = MAFIA
        elif m > 0 and k > 0 and n == 2:
            winner = None
        if winner != "none":
            await self._finish(winner)

    async def _finish(self, winner):
        if self.over and self.phase == "end":
            return
        self.over = True
        self.phase = "end"
        self.winner = winner
        self.deadline = 0
        ps = list(self.players.values())
        if winner in (TOWN, MAFIA):
            self.winners = {p.uid for p in ps if p.team == winner}
        elif winner == "maniac":
            self.winners = {p.uid for p in ps if p.role == "maniac"}
        self.winners |= self.jester_won
        win_lines = "\n".join(f"🏅 {p.link} — {p.r.emoji} {p.r.name}" for p in ps if p.uid in self.winners) or "—"
        others = "\n".join(f"{'❤️' if p.alive else '💀'} {p.link} — {p.r.emoji} {p.r.name}"
                           for p in ps if p.uid not in self.winners)
        text = f"🏁 <b>O'yin tugadi!</b> ({self.round} tun)\n{WIN_TITLE.get(winner, WIN_TITLE[None])}\n\n🏆 G'oliblar:\n{win_lines}"
        if others:
            text += f"\n\n📜 Boshqa o'yinchilar:\n{others}"
        await self.say(text)
        if self.on_finish:
            await self._safe(self.on_finish(self))
        await self._safe(self.t.finished(self))

    # ------------------------------------------------------------ mini ilova uchun holat
    def view(self, uid: int) -> dict:
        me = self.get(uid)

        def pv(p: Player) -> dict:
            show = self.over or not p.alive or p.uid == uid or (me and me.team == MAFIA and p.team == MAFIA)
            d = {"id": p.uid, "name": p.name, "alive": p.alive, "ai": p.ai, "death": p.death,
                 "ally": bool(me and me.party and p.party == me.party and p is not me and self.team_mode)}
            if show:
                d["role"] = p.role
            if self.phase == "vote":
                d["votes"] = sum(1 for v in self.votes.values() if v == p.uid)
                d["voted"] = p.uid in self.votes
            if self.over:
                d["winner"] = p.uid in self.winners
            return d

        actions = []
        if me and me.alive and self.phase == "night":
            for kind in self.allowed_kinds(me):
                actions.append({"kind": kind, "targets": [x.uid for x in self.targets(me, kind)]})
        confirm = None
        if self.phase == "confirm" and self.candidate:
            confirm = {
                "candidate": self.candidate,
                "yes": sum(1 for v in self.confirms.values() if v),
                "no": sum(1 for v in self.confirms.values() if not v),
                "mine": self.confirms.get(uid),
                "can": bool(me and me.alive and uid != self.candidate),
            }
        my = None
        if me:
            r = me.r
            my = {"role": me.role, "name": r.name, "emoji": r.emoji, "team": r.team, "desc": r.desc, "tip": r.tip,
                  "alive": me.alive, "shield": me.shield, "docs": me.docs,
                  "mates": [m.uid for m in self.players.values() if me.team == MAFIA and m.team == MAFIA and m is not me],
                  "allies": [a.uid for a in self.allies(me)], "newbie": me.newbie}
        choice = self.actions.get(uid)
        return {
            "id": self.id, "mode": self.mode, "team_mode": self.team_mode, "phase": self.phase, "round": self.round,
            "deadline": self.deadline, "now": time.time(), "over": self.over, "winner": self.winner,
            "me": my,
            "players": [pv(p) for p in self.players.values()],
            "actions": actions,
            "choice": {"kind": choice[0], "target": choice[1]} if choice else None,
            "vote": self.votes.get(uid) if self.phase == "vote" else None,
            "can_vote": bool(me and me.alive and self.phase == "vote"),
            "confirm": confirm,
            "chat_channel": self.chat_channel(uid),
            "last_word": uid in self.last_words,
            "composition": [{"role": r, "n": n} for r, n in self.composition()] if self.phase != "lobby" else [],
            "log": [{"t": x["t"], "text": x["text"], "me": x["to"] is not None}
                    for x in self.log if x["to"] is None or uid in x["to"]][-80:],
            "chat": self.visible_chat(uid),
            "reward": self.rewards.get(uid),
        }
