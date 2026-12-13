"""Ma'lumotlar bazasi (PostgreSQL yoki SQLite) — SQLAlchemy async."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, delete, func, inspect, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import DATABASE_URL, START_MONEY


def _url(u: str) -> str:
    if u.startswith("postgres://"):
        return "postgresql+asyncpg://" + u[len("postgres://"):]
    if u.startswith("postgresql://"):
        return "postgresql+asyncpg://" + u[len("postgresql://"):]
    return u


engine = create_async_engine(_url(DATABASE_URL), pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    money: Mapped[int] = mapped_column(Integer, default=START_MONEY)
    diamonds: Mapped[int] = mapped_column(Integer, default=0)
    rating: Mapped[int] = mapped_column(Integer, default=0)
    games: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    shield: Mapped[int] = mapped_column(Integer, default=0)
    docs: Mapped[int] = mapped_column(Integer, default=0)
    clan_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tutorial_done: Mapped[bool] = mapped_column(Boolean, default=False)
    hints: Mapped[bool] = mapped_column(Boolean, default=True)
    banned: Mapped[bool] = mapped_column(Boolean, default=False)
    last_bonus: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active_role: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "Aktiv rol"
    created: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Group(Base):
    __tablename__ = "groups"
    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String(256), default="")
    reg_time: Mapped[int] = mapped_column(Integer, default=90)
    night_time: Mapped[int] = mapped_column(Integer, default=45)
    day_time: Mapped[int] = mapped_column(Integer, default=60)
    vote_time: Mapped[int] = mapped_column(Integer, default=40)
    items: Mapped[bool] = mapped_column(Boolean, default=True)
    silence: Mapped[bool] = mapped_column(Boolean, default=True)
    min_players: Mapped[int] = mapped_column(Integer, default=4)
    team_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    disabled_roles: Mapped[str] = mapped_column(String(400), default="")  # vergul bilan
    forced_roles: Mapped[str] = mapped_column(String(400), default="")  # doim qo'shiladigan rollar
    games: Mapped[int] = mapped_column(Integer, default=0)


class Clan(Base):
    __tablename__ = "clans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(32), unique=True)
    emoji: Mapped[str] = mapped_column(String(8), default="🛡")
    owner_id: Mapped[int] = mapped_column(BigInteger)
    points: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Channel(Base):
    __tablename__ = "channels"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat: Mapped[str] = mapped_column(String(128), unique=True)  # @username yoki -100...
    url: Mapped[str] = mapped_column(String(256), default="")


class GroupMember(Base):
    """Guruhda yozgan a'zolar — /chaqir buyrug'i ularni o'yinga chaqiradi."""
    __tablename__ = "group_members"
    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), default="")
    seen: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class GameLog(Base):
    __tablename__ = "game_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    mode: Mapped[str] = mapped_column(String(16))
    players: Mapped[int] = mapped_column(Integer)
    winner: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# Eski bazaga yangi ustunlarni qo'shish (create_all ularni qo'shmaydi)
MIGRATIONS = [
    ("users", "last_bonus", "TIMESTAMP"),
    ("users", "active_role", "VARCHAR(16)"),
    ("groups", "team_mode", "BOOLEAN DEFAULT FALSE"),
    ("groups", "disabled_roles", "VARCHAR(400) DEFAULT ''"),
    ("groups", "forced_roles", "VARCHAR(400) DEFAULT ''"),
]


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        def columns(sync_conn, table):
            return {c["name"] for c in inspect(sync_conn).get_columns(table)}

        for table, col, ddl in MIGRATIONS:
            if col not in await conn.run_sync(columns, table):
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


# ------------------------------------------------------------------ users
async def get_user(uid: int) -> User | None:
    async with Session() as s:
        return await s.get(User, uid)


async def ensure_user(uid: int, name: str, username: str | None = None) -> tuple[User, bool]:
    """(user, yangi_mi)"""
    async with Session() as s:
        u = await s.get(User, uid)
        if u:
            if name and (u.name != name or u.username != username):
                u.name, u.username = name[:128], username
                await s.commit()
            return u, False
        u = User(id=uid, name=(name or "O'yinchi")[:128], username=username, money=START_MONEY)
        s.add(u)
        await s.commit()
        return u, True


async def set_user(uid: int, **fields):
    async with Session() as s:
        await s.execute(update(User).where(User.id == uid).values(**fields))
        await s.commit()


async def add_user(uid: int, **deltas):
    """Qiymatlarni oshirish/kamaytirish: add_user(id, money=100, wins=1)."""
    values = {k: getattr(User, k) + v for k, v in deltas.items() if v}
    if not values:
        return
    async with Session() as s:
        await s.execute(update(User).where(User.id == uid).values(**values))
        await s.commit()


async def spend(uid: int, money: int = 0, diamonds: int = 0, **gain) -> bool:
    """Pul yetarli bo'lsa yechib, buyum qo'shadi (atomar)."""
    async with Session() as s:
        q = update(User).where(User.id == uid, User.money >= money, User.diamonds >= diamonds).values(
            money=User.money - money, diamonds=User.diamonds - diamonds,
            **{k: getattr(User, k) + v for k, v in gain.items()},
        )
        r = await s.execute(q)
        await s.commit()
        return r.rowcount > 0


async def top_users(limit: int = 20) -> list[User]:
    async with Session() as s:
        r = await s.execute(select(User).where(User.banned.is_(False)).order_by(User.rating.desc(), User.wins.desc()).limit(limit))
        return list(r.scalars())


async def user_rank(uid: int) -> int:
    async with Session() as s:
        u = await s.get(User, uid)
        if not u:
            return 0
        r = await s.execute(select(func.count()).select_from(User).where(User.rating > u.rating))
        return r.scalar_one() + 1


async def all_user_ids() -> list[int]:
    async with Session() as s:
        r = await s.execute(select(User.id).where(User.banned.is_(False)))
        return list(r.scalars())


async def claim_bonus(uid: int, amount: int) -> tuple[bool, int]:
    """Kunlik bonus. (olindi_mi, keyingisigacha_soniya)"""
    now = datetime.utcnow()
    async with Session() as s:
        u = await s.get(User, uid)
        if not u:
            return False, 0
        if u.last_bonus and (now - u.last_bonus).total_seconds() < 86400:
            return False, int(86400 - (now - u.last_bonus).total_seconds())
        u.last_bonus = now
        u.money += amount
        await s.commit()
        return True, 0


# ------------------------------------------------------------------ groups
async def ensure_group(chat_id: int, title: str = "") -> Group:
    async with Session() as s:
        g = await s.get(Group, chat_id)
        if not g:
            g = Group(chat_id=chat_id, title=title[:256])
            s.add(g)
            await s.commit()
        elif title and g.title != title:
            g.title = title[:256]
            await s.commit()
        return g


async def set_group(chat_id: int, **fields):
    async with Session() as s:
        await s.execute(update(Group).where(Group.chat_id == chat_id).values(**fields))
        await s.commit()


# ------------------------------------------------------------------ clans
async def create_clan(owner: int, name: str, emoji: str = "🛡") -> Clan | None:
    async with Session() as s:
        exists = await s.execute(select(Clan).where(func.lower(Clan.name) == name.lower()))
        if exists.scalar_one_or_none():
            return None
        c = Clan(name=name, owner_id=owner, emoji=emoji)
        s.add(c)
        await s.commit()
        await s.execute(update(User).where(User.id == owner).values(clan_id=c.id))
        await s.commit()
        return c


async def get_clan(cid: int) -> Clan | None:
    async with Session() as s:
        return await s.get(Clan, cid)


async def list_clans(limit: int = 30) -> list[dict]:
    async with Session() as s:
        members = select(User.clan_id, func.count().label("n")).where(User.clan_id.is_not(None)).group_by(User.clan_id).subquery()
        r = await s.execute(
            select(Clan, func.coalesce(members.c.n, 0)).outerjoin(members, members.c.clan_id == Clan.id)
            .order_by(Clan.points.desc()).limit(limit)
        )
        return [{"id": c.id, "name": c.name, "emoji": c.emoji, "points": c.points, "members": n, "owner": c.owner_id}
                for c, n in r.all()]


async def clan_members(cid: int) -> list[User]:
    async with Session() as s:
        r = await s.execute(select(User).where(User.clan_id == cid).order_by(User.rating.desc()))
        return list(r.scalars())


async def add_clan_points(cid: int, pts: int):
    async with Session() as s:
        await s.execute(update(Clan).where(Clan.id == cid).values(points=Clan.points + pts))
        await s.commit()


async def delete_clan(cid: int):
    async with Session() as s:
        await s.execute(update(User).where(User.clan_id == cid).values(clan_id=None))
        await s.execute(delete(Clan).where(Clan.id == cid))
        await s.commit()


# ------------------------------------------------------------------ channels
async def list_channels() -> list[Channel]:
    async with Session() as s:
        r = await s.execute(select(Channel))
        return list(r.scalars())


async def add_channel(chat: str, url: str):
    async with Session() as s:
        s.add(Channel(chat=chat, url=url))
        await s.commit()


async def del_channel(chat: str):
    async with Session() as s:
        await s.execute(delete(Channel).where(Channel.chat == chat))
        await s.commit()


# ------------------------------------------------------------------ stats
async def log_game(chat_id, mode: str, players: int, winner):
    async with Session() as s:
        s.add(GameLog(chat_id=chat_id, mode=mode, players=players, winner=winner))
        if chat_id:
            await s.execute(update(Group).where(Group.chat_id == chat_id).values(games=Group.games + 1))
        await s.commit()


async def stats() -> dict:
    async with Session() as s:
        users = (await s.execute(select(func.count()).select_from(User))).scalar_one()
        groups = (await s.execute(select(func.count()).select_from(Group))).scalar_one()
        games = (await s.execute(select(func.count()).select_from(GameLog))).scalar_one()
        clans = (await s.execute(select(func.count()).select_from(Clan))).scalar_one()
        return {"users": users, "groups": groups, "games": games, "clans": clans}


# ------------------------------------------------------------------ guruh a'zolari
_seen_cache: dict[tuple[int, int], float] = {}


async def touch_member(chat_id: int, user_id: int, name: str):
    import time as _t
    key = (chat_id, user_id)
    if _t.time() - _seen_cache.get(key, 0) < 3600:  # soatiga bir marta yozamiz
        return
    _seen_cache[key] = _t.time()
    async with Session() as s:
        m = await s.get(GroupMember, (chat_id, user_id))
        if m:
            m.name = (name or "")[:128]
            m.seen = datetime.utcnow()
        else:
            s.add(GroupMember(chat_id=chat_id, user_id=user_id, name=(name or "")[:128], seen=datetime.utcnow()))
        await s.commit()


async def group_members(chat_id: int, limit: int = 300) -> list[GroupMember]:
    async with Session() as s:
        r = await s.execute(select(GroupMember).where(GroupMember.chat_id == chat_id)
                            .order_by(GroupMember.seen.desc()).limit(limit))
        return list(r.scalars())
