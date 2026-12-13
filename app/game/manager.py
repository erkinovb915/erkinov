"""Faol o'yinlar va mini ilova xonalarini boshqarish, mukofotlar."""
from __future__ import annotations

import logging
import random
import string
import time
import uuid

from .. import db
from . import ai
from .roles import ROLES
from .engine import Game, GameSettings

log = logging.getLogger(__name__)

PRACTICE_SETTINGS = dict(night=35, day=35, vote=30, confirm=20, afk_limit=99)
ROOM_SETTINGS = dict(night=40, day=60, vote=35, confirm=20)


class Room:
    def __init__(self, owner: int, name: str, public: bool, max_players: int, practice: bool = False,
                 team: bool = False):
        self.id = uuid.uuid4().hex[:6]
        self.code = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        self.owner = owner
        self.name = name[:30] or "Xona"
        self.public = public
        self.max = max(4, min(30, max_players))
        self.practice = practice
        self.team = team  # jamoaviy rejim
        self.off: set[str] = set()  # o'chirilgan rollar
        self.add: set[str] = set()  # doim qo'shiladigan rollar
        self.players: list[dict] = []  # {id, name, ai}
        self.chat: list[dict] = []
        self.game: Game | None = None
        self.created = time.time()
        self._cid = 0

    @property
    def status(self) -> str:
        if self.game and not self.game.over:
            return "playing"
        if self.game and self.game.over:
            return "finished"
        return "waiting"

    def has(self, uid: int) -> bool:
        return any(p["id"] == uid for p in self.players)

    def humans(self) -> list[dict]:
        return [p for p in self.players if not p["ai"]]

    def summary(self) -> dict:
        return {"id": self.id, "name": self.name, "public": self.public, "max": self.max,
                "count": len(self.players), "status": self.status, "team": self.team, "practice": self.practice,
                "owner_name": next((p["name"] for p in self.players if p["id"] == self.owner), "")}


class Party:
    """Do'stlar jamoasi (30 kishigacha). Jamoaviy rejimda ular doim bir tomonda o'ynaydi."""
    MAX = 30

    def __init__(self, leader: int, name: str):
        self.id = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        self.leader = leader
        self.members: dict[int, str] = {leader: name}
        self.created = time.time()

    def summary(self) -> dict:
        return {"id": self.id, "leader": self.leader,
                "members": [{"id": u, "name": n} for u, n in self.members.items()]}


class Manager:
    def __init__(self):
        self.games: dict[str, Game] = {}
        self.by_chat: dict[int, Game] = {}
        self.user_game: dict[int, str] = {}
        self.rooms: dict[str, Room] = {}
        self.user_room: dict[int, str] = {}
        self.parties: dict[str, Party] = {}
        self.user_party: dict[int, str] = {}

    # ---------------------------------------------------------------- party
    def party_of(self, uid: int) -> Party | None:
        pid = self.user_party.get(uid)
        return self.parties.get(pid) if pid else None

    def create_party(self, uid: int, name: str) -> Party:
        old = self.party_of(uid)
        if old:
            return old
        p = Party(uid, name)
        self.parties[p.id] = p
        self.user_party[uid] = p.id
        return p

    def join_party(self, uid: int, name: str, code: str) -> tuple[bool, str, Party | None]:
        p = self.parties.get((code or "").strip().upper())
        if not p:
            return False, "Bunday jamoa topilmadi yoki u tarqatib yuborilgan", None
        if uid in p.members:
            return True, "Siz allaqachon shu jamoadasiz", p
        if len(p.members) >= Party.MAX:
            return False, f"Jamoa to'la (eng ko'pi {Party.MAX} kishi)", None
        if self.game_of(uid):
            return False, "Avval hozirgi o'yiningizni tugating", None
        self.leave_party(uid)
        p.members[uid] = name
        self.user_party[uid] = p.id
        return True, "ok", p

    def leave_party(self, uid: int) -> Party | None:
        p = self.party_of(uid)
        self.user_party.pop(uid, None)
        if not p:
            return None
        p.members.pop(uid, None)
        if not p.members:
            self.parties.pop(p.id, None)
        elif p.leader == uid:
            p.leader = next(iter(p.members))
        return p

    async def prepare_players(self, g: Game):
        """O'yin boshlanishidan oldin: buyumlar, yangi o'yinchi belgisi, partylar."""
        for p in g.humans():
            u = await db.get_user(p.uid)
            if u:
                if g.s.items and g.mode != "practice":
                    p.shield, p.docs = u.shield, u.docs
                p.newbie = bool(u.hints and u.games < 3)
                if g.mode != "practice" and u.active_role in ROLES:
                    p.want_role = u.active_role
            if g.team_mode:
                party = self.party_of(p.uid)
                # party faqat shu o'yinda kamida 2 a'zosi bo'lsa hisobga olinadi
                if party and sum(1 for m in party.members if m in g.players) >= 2:
                    p.party = party.id

    # ---------------------------------------------------------------- umumiy
    def game_of(self, uid: int) -> Game | None:
        gid = self.user_game.get(uid)
        g = self.games.get(gid) if gid else None
        if g and g.over:
            return None
        return g

    def register(self, g: Game):
        self.games[g.id] = g
        g.on_finish = self.on_finish

    def bind(self, g: Game):
        for p in g.players.values():
            if not p.ai:
                self.user_game[p.uid] = g.id

    def release(self, g: Game):
        for p in g.players.values():
            if self.user_game.get(p.uid) == g.id:
                del self.user_game[p.uid]
        if g.chat_id and self.by_chat.get(g.chat_id) is g:
            del self.by_chat[g.chat_id]

    def forget(self, g: Game):
        self.release(g)
        self.games.pop(g.id, None)

    async def on_finish(self, g: Game):
        self.release(g)
        humans = g.humans()
        try:
            await db.log_game(g.chat_id, g.mode, len(g.players), g.winner if isinstance(g.winner, str) else None)
        except Exception:  # noqa: BLE001
            log.exception("log_game")
        for uid in g.granted:  # ishlatilgan aktiv rollar sarflanadi
            try:
                await db.set_user(uid, active_role=None)
            except Exception:  # noqa: BLE001
                log.exception("active_role")
        for p in humans:
            win = p.uid in g.winners
            if g.mode == "practice":
                money, rating = (40 if win else 15), 0
            else:
                money = (120 if win else 30) + (20 if p.alive else 0)
                rating = 20 if win else 3
            used = g.used_items.get(p.uid, {})
            try:
                await db.add_user(p.uid, games=1, wins=int(win), money=money, rating=rating,
                                  shield=-used.get("shield", 0), docs=-used.get("docs", 0))
                if win and g.mode != "practice":
                    u = await db.get_user(p.uid)
                    if u and u.clan_id:
                        await db.add_clan_points(u.clan_id, 10)
            except Exception:  # noqa: BLE001
                log.exception("mukofot")
            head = "🏆 G'alaba!" if win else "😔 Mag'lubiyat"
            g.rewards[p.uid] = f"{head}  +{money}$" + (f"  +{rating}⭐️" if rating else "")
        if not g.chat_id:
            return
        # guruh o'yini xotiradan keyinroq o'chadi (ilova holati uchun kerak emas)
        self.games.pop(g.id, None)

    # ---------------------------------------------------------------- xonalar
    def room_of(self, uid: int) -> Room | None:
        rid = self.user_room.get(uid)
        return self.rooms.get(rid) if rid else None

    def public_rooms(self) -> list[dict]:
        rooms = [r for r in self.rooms.values() if r.public and not r.practice and r.humans()]
        rooms.sort(key=lambda r: (r.status != "waiting", -len(r.players)))
        return [r.summary() for r in rooms[:30]]

    def find_room(self, key: str) -> Room | None:
        key = (key or "").strip().upper()
        return self.rooms.get(key.lower()) or next((r for r in self.rooms.values() if r.code == key), None)

    def create_room(self, uid: int, name: str, title: str, public: bool, max_players: int, practice=False,
                    team=False) -> Room:
        self.leave_room(uid)
        r = Room(uid, title or f"{name}ning xonasi", public, max_players, practice, team)
        r.players.append({"id": uid, "name": name, "ai": False})
        self.rooms[r.id] = r
        self.user_room[uid] = r.id
        return r

    def join_room(self, uid: int, name: str, r: Room) -> tuple[bool, str]:
        if r.has(uid):
            self.user_room[uid] = r.id
            return True, "ok"
        if self.game_of(uid):
            return False, "Siz hozir boshqa o'yindasiz"
        if r.status == "playing":
            return False, "Bu xonada o'yin ketyapti, tugashini kuting"
        if len(r.players) >= r.max:
            # bot bo'lsa uning o'rnini egallaymiz
            bot = next((p for p in r.players if p["ai"]), None)
            if not bot:
                return False, "Xona to'la"
            r.players.remove(bot)
        self.leave_room(uid)
        r.players.append({"id": uid, "name": name, "ai": False})
        self.user_room[uid] = r.id
        self.room_chat(r, 0, "", f"👋 {name} xonaga kirdi")
        return True, "ok"

    def leave_room(self, uid: int):
        r = self.room_of(uid)
        self.user_room.pop(uid, None)
        if not r:
            return
        if r.game and not r.game.over:
            r.game.leave(uid)
            self.user_game.pop(uid, None)
        name = next((p["name"] for p in r.players if p["id"] == uid), "")
        r.players = [p for p in r.players if p["id"] != uid]
        if not r.humans():
            if r.game:
                r.game.stop()
                self.forget(r.game)
            self.rooms.pop(r.id, None)
            return
        if r.owner == uid:
            r.owner = r.humans()[0]["id"]
        self.room_chat(r, 0, "", f"🚪 {name} xonadan chiqdi")

    def add_bots(self, r: Room, count: int | None = None):
        free = r.max - len(r.players)
        count = free if count is None else min(count, free)
        taken = {p["name"].replace("🤖 ", "") for p in r.players}
        for nm in ai.ai_names(count, taken):
            r.players.append({"id": -random.randint(1000, 10 ** 9), "name": nm, "ai": True})

    def kick_bots(self, r: Room):
        r.players = [p for p in r.players if not p["ai"]]

    def room_chat(self, r: Room, uid: int, name: str, text: str):
        r._cid += 1
        r.chat.append({"id": r._cid, "uid": uid, "name": name, "text": text[:300], "ch": "all", "t": time.time()})
        r.chat = r.chat[-100:]

    async def start_room(self, r: Room) -> tuple[bool, str]:
        if r.status == "playing":
            return False, "O'yin allaqachon ketyapti"
        if len(r.players) < 4:
            return False, "Kamida 4 o'yinchi kerak (bot qo'shishingiz mumkin)"
        for p in r.humans():
            other = self.game_of(p["id"])
            if other and (not r.game or other is not r.game):
                return False, f"{p['name']} boshqa o'yinda"
        st = GameSettings(**(PRACTICE_SETTINGS if r.practice else ROOM_SETTINGS))
        st.max_players = 30
        if not r.practice:
            st.disabled, st.forced = frozenset(r.off), frozenset(r.add)
        g = Game("practice" if r.practice else "room", st, title=r.name)
        for p in r.players:
            g.add_player(p["id"], p["name"], p["ai"])
        if r.game:
            self.forget(r.game)
        r.game = g
        self.register(g)
        self.bind(g)
        g.team_mode = r.team
        await self.prepare_players(g)
        g.start()
        return True, "ok"

    async def practice(self, uid: int, name: str, size: int = 8) -> Room:
        r = self.create_room(uid, name, "🤖 Mashq o'yini", False, size, practice=True)
        self.add_bots(r)
        await self.start_room(r)
        return r

    def cleanup(self):
        """Eski bo'sh xonalarni tozalash."""
        now = time.time()
        for r in list(self.rooms.values()):
            if r.status != "playing" and now - r.created > 6 * 3600 and not r.humans():
                self.rooms.pop(r.id, None)


M = Manager()
