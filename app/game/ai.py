"""Mashq o'yini uchun sun'iy o'yinchilar (botlar) mantig'i."""
import random
from collections import Counter

from .roles import MAFIA

AI_NAMES = [
    "Aziz", "Dilnoza", "Jasur", "Madina", "Sardor", "Nilufar", "Bekzod", "Malika",
    "Otabek", "Shahzoda", "Rustam", "Kamola", "Javohir", "Zarina", "Doniyor", "Gulnora",
]

DAY_PHRASES = [
    "Menimcha {x} shubhali 🤔",
    "{x}, kecha nima qilding? Ochig'ini ayt",
    "Men tinch aholiman, menga ishoninglar 🙏",
    "{x} juda jim o'tiribdi... bu yaxshi emas",
    "Shoshmaylik, avval o'ylab olaylik",
    "Doktor, iltimos bugun meni davola 😅",
    "{x} kechadan beri gapni boshqa tomonga buryapti",
    "Kim Komissar bo'lsa, ma'lumot bersin!",
    "Men {x} ga ovoz beraman",
    "Bu safar xato qilmaylik, do'stlar",
]

NIGHT_MAFIA_PHRASES = [
    "{x} ni olib tashlaylik", "Komissarni topishimiz kerak", "Men {x} ga ovoz beraman", "Kelishdik 👌",
]


def ai_names(count: int, taken: set[str]) -> list[str]:
    pool = [n for n in AI_NAMES if n not in taken]
    random.shuffle(pool)
    while len(pool) < count:
        pool.append(f"Bot{len(pool) + 1}")
    return [f"🤖 {n}" for n in pool[:count]]


def pick_night(game, p):
    kinds = game.allowed_kinds(p)
    if not kinds:
        return None
    mem = game.ai_mem.setdefault(p.uid, set())
    kind = kinds[0]
    if "shoot" in kinds:
        known = [u for u in mem if game.players[u].alive]
        if known:
            return "shoot", known[0]
        kind = "check"
    targets = game.targets(p, kind)
    if not targets:
        return None
    if kind == "heal":
        me = [t for t in targets if t.uid == p.uid]
        if me and random.random() < 0.3:
            return kind, p.uid
        accused_by = [t for t in targets if t.uid in game.claimed_kom]
        if accused_by:
            return kind, accused_by[0].uid
    if kind == "snipe":
        # yagona o'q: faqat ayblangan yoki aniq ma'lum odamga, aks holda kutadi
        known = [t for t in targets if t.uid in game.accused or t.uid in mem]
        if known and game.round >= 2 and random.random() < 0.7:
            return kind, known[0].uid
        return None
    if kind in ("guard", "gift"):
        kom = [t for t in targets if t.uid in game.claimed_kom]
        if kom:
            return kind, kom[0].uid
    if kind in ("kill", "mkill", "rob"):
        dangerous = [t for t in targets if t.uid in game.claimed_kom]
        if dangerous and random.random() < 0.8:
            return kind, dangerous[0].uid
    return kind, random.choice(targets).uid


def pick_vote(game, p) -> int:
    cands = [x for x in game.alive() if x.uid != p.uid]
    if p.team == MAFIA:
        cands = [x for x in cands if x.team != MAFIA] or cands
    ids = {x.uid for x in cands}
    accused = [u for u in game.accused if u in ids and game.players[u].alive]
    if accused and p.team != MAFIA and random.random() < 0.85:
        return accused[0]
    cnt = Counter(v for v in game.votes.values() if v and v in ids)
    if cnt and random.random() < 0.55:
        return cnt.most_common(1)[0][0]
    if random.random() < 0.12 or not cands:
        return 0
    return random.choice(cands).uid


def pick_confirm(game, p) -> bool:
    cand = game.players.get(game.candidate)
    if not cand:
        return False
    if p.team == MAFIA:
        return cand.team != MAFIA
    if cand.uid in game.accused:
        return True
    return random.random() < 0.6


def day_phrase(game, p) -> str | None:
    others = [x for x in game.alive() if x.uid != p.uid]
    if not others:
        return None
    if p.role == "kom":
        known = [u for u in game.ai_mem.get(p.uid, set()) if game.players[u].alive]
        if known:
            x = game.players[known[0]]
            game.accused.append(x.uid) if x.uid not in game.accused else None
            game.claimed_kom.add(p.uid)
            return f"Men Komissarman! 🕵️ {x.name} — MAFIYA! Unga ovoz beringlar!"
    if p.team == MAFIA:
        others = [x for x in others if x.team != MAFIA] or others
    x = random.choice(others)
    return random.choice(DAY_PHRASES).format(x=x.name)


def mafia_phrase(game, p, target_name: str) -> str:
    return random.choice(NIGHT_MAFIA_PHRASES).format(x=target_name)
