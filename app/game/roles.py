"""Mafia rollari va ularni o'yinchilar soniga qarab tarqatish."""
from dataclasses import dataclass

TOWN, MAFIA, SOLO = "town", "mafia", "solo"

TEAM_NAMES = {TOWN: "Tinch aholi", MAFIA: "Mafiya", SOLO: "Yolg'iz"}


@dataclass(frozen=True)
class Role:
    key: str
    name: str
    emoji: str
    team: str
    action: str | None  # tungi harakat turi
    desc: str
    tip: str

    @property
    def title(self) -> str:
        return f"{self.emoji} {self.name}"


ROLES: dict[str, Role] = {
    "civ": Role(
        "civ", "Tinch aholi", "👨‍🌾", TOWN, None,
        "Kechasi uxlaysiz. Kunduzi boshqalar bilan muhokama qilib, mafiyani topasiz va ovoz berib uni o'yindan chiqarasiz.",
        "Kim asossiz ayblayotganiga, kim juda jim o'tirganiga e'tibor bering.",
    ),
    "don": Role(
        "don", "Don", "🤵", MAFIA, "kill",
        "Mafiya boshlig'isiz. Har kechasi kimni o'ldirishni oxirgi bo'lib SIZ hal qilasiz.",
        "Mafiyadoshlaringiz bilan yashirin chatda kelishib oling. Kunduzi o'zingizni tinch aholidek tuting.",
    ),
    "mafia": Role(
        "mafia", "Mafiya", "🔫", MAFIA, "kill",
        "Mafiya a'zosisiz. Kechasi jamoangiz bilan birga kimni o'ldirishni tanlaysiz.",
        "Donning tanlovini qo'llab-quvvatlang. Kunduzi boshqa odamga shubha uyg'oting.",
    ),
    "kom": Role(
        "kom", "Komissar", "🕵️", TOWN, "kom",
        "Shahar himoyachisisiz. Har kechasi bitta o'yinchini TEKSHIRASIZ (rolini bilasiz) yoki OTASIZ.",
        "Avval tekshiring, mafiyani aniq topgach — oting yoki kunduzi hammaga ayting.",
    ),
    "serj": Role(
        "serj", "Serjant", "👮", TOWN, None,
        "Komissarning yordamchisisiz. Uning tekshiruv natijalarini bilib turasiz. Komissar o'lsa, o'rniga siz Komissar bo'lasiz.",
        "Komissarni oshkor qilmang — u tirik ekan, siz ma'lumot olib turasiz.",
    ),
    "doc": Role(
        "doc", "Doktor", "👨‍⚕️", TOWN, "heal",
        "Har kechasi bitta odamni davolaysiz — uni o'limdan qutqarasiz. O'zingizni faqat bir marta davolay olasiz.",
        "Komissar kimligini bilsangiz, uni himoya qiling.",
    ),
    "lover": Role(
        "lover", "Ma'shuqa", "💃", TOWN, "block",
        "Kechasi bitta odamning yoniga borasiz — u o'sha kechasi hech narsa qila olmaydi.",
        "Shubhali odamni band qilsangiz, mafiya uning qo'li bilan o'ldira olmaydi.",
    ),
    "maniac": Role(
        "maniac", "Manyak", "🔪", SOLO, "mkill",
        "Hech kimning tarafida emassiz. Har kechasi bittadan o'ldirasiz. Oxirida yolg'iz qolsangiz — g'alaba sizniki.",
        "Mafiya va tinch aholi bir-birini yo'q qilishiga yordam bering.",
    ),
    "lawyer": Role(
        "lawyer", "Advokat", "👨‍💼", MAFIA, "protect",
        "Mafiya tarafidasiz. Kechasi bitta mafiyani himoya qilasiz: Komissar uni tekshirsa, «Tinch aholi» bo'lib ko'rinadi.",
        "Eng ko'p shubha tushgan mafiyadoshingizni himoya qiling.",
    ),
    "bum": Role(
        "bum", "Daydi", "🧙", TOWN, "visit",
        "Kechasi biror o'yinchining uyi yonida tunaysiz va o'sha kechasi unga kim kelganini ko'rasiz.",
        "Kimdir o'lsa-yu, siz o'sha uyda bo'lsangiz — qotilni ko'rgan bo'lasiz!",
    ),
    "kami": Role(
        "kami", "Kamikadze", "💣", TOWN, None,
        "Sizni kechasi o'ldirishga kelgan odam siz bilan birga portlaydi.",
        "O'zingizni muhim rol qilib ko'rsating — mafiya sizga keladi va o'zi ham o'ladi.",
    ),
    "lucky": Role(
        "lucky", "Omadli", "🍀", TOWN, None,
        "Kechasi sizni o'ldirishmoqchi bo'lishsa, 50% ehtimol bilan tirik qolasiz.",
        "Tirik qolsangiz — sizga kim hujum qilganini o'ylab ko'ring.",
    ),
    "jester": Role(
        "jester", "Masxaraboz", "🤡", SOLO, None,
        "Maqsadingiz — kunduzi ovoz bilan osilish! Shunda alohida g'alaba olasiz.",
        "O'zingizni shubhali tuting, lekin juda ochiq emas.",
    ),
}

# (kerakli minimal o'yinchilar soni, rol)
SPECIAL_ORDER = [
    (4, "kom"), (4, "doc"), (6, "lover"), (7, "bum"), (8, "maniac"),
    (9, "serj"), (10, "lawyer"), (11, "lucky"), (12, "kami"), (13, "jester"),
]

ACTION_KINDS = {
    "kill": ["kill"], "kom": ["check", "shoot"], "heal": ["heal"], "block": ["block"],
    "protect": ["protect"], "visit": ["visit"], "mkill": ["mkill"],
}

KIND_TEXT = {
    "kill": ("🔫", "O'ldirish", "Kimni o'ldiramiz?"),
    "check": ("🔍", "Tekshirish", "Kimni tekshiramiz?"),
    "shoot": ("🔫", "Otish", "Kimni otamiz?"),
    "heal": ("💊", "Davolash", "Kimni davolaymiz?"),
    "block": ("💋", "Mehmonga borish", "Kimning yoniga boramiz?"),
    "protect": ("⚖️", "Himoya", "Qaysi mafiyani himoya qilamiz?"),
    "visit": ("🍾", "Tunash", "Kimning uyi yonida tunaymiz?"),
    "mkill": ("🔪", "O'ldirish", "Navbatdagi qurbon kim?"),
}


def mafia_count(n: int) -> int:
    return max(1, round(n / 3.5))


def distribute(n: int) -> list[str]:
    """n ta o'yinchi uchun rollar ro'yxati (aralashtirilmagan)."""
    m = mafia_count(n)
    specials = [r for need, r in SPECIAL_ORDER if n >= need]
    roles = ["don"]
    lawyer = "lawyer" in specials and m >= 2
    plain_mafia = m - 1 - (1 if lawyer else 0)
    roles += ["mafia"] * max(0, plain_mafia)
    if lawyer:
        roles.append("lawyer")
    for r in specials:
        if r == "lawyer":
            continue
        if len(roles) >= n:
            break
        roles.append(r)
    roles += ["civ"] * (n - len(roles))
    return roles[:n]
