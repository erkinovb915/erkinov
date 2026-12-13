"""Mafia rollari va ularni o'yinchilar soniga qarab avtomatik tarqatish."""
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
    night_line: str = ""  # guruhga chiqadigan "atmosfera" xabari (ism aytilmaydi)

    @property
    def title(self) -> str:
        return f"{self.emoji} {self.name}"


ROLES: dict[str, Role] = {
    # ------------------------------------------------------------ tinch aholi
    "civ": Role(
        "civ", "Tinch aholi", "👨‍🌾", TOWN, None,
        "Kechasi uxlaysiz. Kunduzi boshqalar bilan muhokama qilib, mafiyani topasiz va ovoz berib uni o'yindan chiqarasiz.",
        "Kim asossiz ayblayotganiga, kim juda jim o'tirganiga e'tibor bering.",
    ),
    "kom": Role(
        "kom", "Komissar", "🕵️", TOWN, "kom",
        "Shahar himoyachisisiz. Har kechasi bitta o'yinchini TEKSHIRASIZ (rolini bilasiz) yoki OTASIZ.",
        "Avval tekshiring, mafiyani aniq topgach — oting yoki kunduzi hammaga ayting.",
        "🕵️ Komissar to'pponchasini olib, navbatchilikka chiqdi...",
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
        "👨‍⚕️ Doktor dori sumkasini olib, navbatdagi chaqiruvga yo'l oldi...",
    ),
    "lover": Role(
        "lover", "Ma'shuqa", "💃", TOWN, "block",
        "Kechasi bitta odamning yoniga borasiz — u o'sha kechasi hech narsa qila olmaydi.",
        "Shubhali odamni band qilsangiz, mafiya uning qo'li bilan o'ldira olmaydi.",
        "💃 Ma'shuqa kimningdir eshigini sekin taqillatdi...",
    ),
    "bum": Role(
        "bum", "Daydi", "🧙", TOWN, "visit",
        "Kechasi biror o'yinchining uyi yonida tunaysiz va o'sha kechasi unga kim kelganini ko'rasiz.",
        "Kimdir o'lsa-yu, siz o'sha uyda bo'lsangiz — qotilni ko'rgan bo'lasiz!",
        "🧙 Daydi kimningdir uyi yoniga shisha olish uchun ketdi...",
    ),
    "guard": Role(
        "guard", "Qo'riqchi", "💂", TOWN, "guard",
        "Kechasi bitta o'yinchini qo'riqlaysiz. Unga hujum bo'lsa, o'q sizga tegadi — u tirik qoladi, siz esa halok bo'lasiz.",
        "Komissar yoki Doktorni qo'riqlash — shahar uchun eng katta foyda.",
        "💂 Qo'riqchi kimnidir himoya qilish uchun yo'lga chiqdi...",
    ),
    "walker": Role(
        "walker", "Kezuvchi", "🚶", TOWN, "track",
        "Kechasi bitta o'yinchining ortidan yurasiz va u qaysi uyga borganini (yoki uyda qolganini) bilib olasiz.",
        "Kechasi kimningdir uyiga borgan odam — Doktor yoki qotil bo'lishi mumkin. Ehtiyot bo'ling.",
        "🚶 Kezuvchi kimningdir ortidan jimgina yo'lga tushdi...",
    ),
    "sniper": Role(
        "sniper", "Snayper", "🎯", TOWN, "snipe",
        "Butun o'yin davomida faqat BITTA o'qingiz bor. Kimni otishni yaxshilab o'ylang — xato qilsangiz, begunoh o'ladi.",
        "Komissar mafiyani ko'rsatgach yoki aniq dalil bo'lgach oting.",
        "🎯 Snayper tom ustida nishonga oldi...",
    ),
    "archer": Role(
        "archer", "Kamonchi", "🏹", TOWN, "trap",
        "Kechasi bitta uyni poylaysiz. O'sha uyga o'ldirgani kelgan qotil kamon o'qidan halok bo'ladi, uy egasi esa tirik qoladi.",
        "Mafiya kimga kelishi mumkin bo'lsa, o'sha uyni poylang.",
        "🏹 Kamonchi kamoniga o'q joyladi...",
    ),
    "prof": Role(
        "prof", "Professor", "🧪", TOWN, "gift",
        "Kechasi bitta o'yinchiga sirli quti berasiz: u o'yin davomida bir marta o'limdan qutulib qoladi. Jami 2 ta qutingiz bor.",
        "Qutini shaharga foydali odamga bering — mafiyaga emas!",
        "🧪 Professor sirli qutilarini ko'tarib ko'chaga chiqdi...",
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
    # ------------------------------------------------------------ mafiya
    "don": Role(
        "don", "Don", "🤵", MAFIA, "kill",
        "Mafiya boshlig'isiz. Har kechasi kimni o'ldirishni oxirgi bo'lib SIZ hal qilasiz.",
        "Mafiyadoshlaringiz bilan yashirin chatda kelishib oling. Kunduzi o'zingizni tinch aholidek tuting.",
        "🤵 Don navbatdagi o'ljasini tanladi...",
    ),
    "mafia": Role(
        "mafia", "Mafiya", "🔫", MAFIA, "kill",
        "Mafiya a'zosisiz. Kechasi jamoangiz bilan birga kimni o'ldirishni tanlaysiz.",
        "Donning tanlovini qo'llab-quvvatlang. Kunduzi boshqa odamga shubha uyg'oting.",
    ),
    "lawyer": Role(
        "lawyer", "Advokat", "👨‍💼", MAFIA, "protect",
        "Mafiya tarafidasiz. Kechasi bitta mafiyani himoya qilasiz: Komissar uni tekshirsa, «Tinch aholi» bo'lib ko'rinadi.",
        "Eng ko'p shubha tushgan mafiyadoshingizni himoya qiling.",
        "👨‍💼 Advokat himoya qiladigan mijozini tanladi...",
    ),
    "spy": Role(
        "spy", "Ayg'oqchi", "🦇", MAFIA, "spy",
        "Mafiyaning ko'z-qulog'isiz. Kechasi bitta o'yinchining rolini bilib olasiz — natija butun mafiyaga boradi.",
        "Avval Komissar va Doktorni toping — mafiya ularni birinchi yo'q qiladi.",
        "🦇 Ayg'oqchi o'z harakatini boshladi...",
    ),
    "thief": Role(
        "thief", "O'g'ri", "🥷", MAFIA, "steal",
        "Mafiya tarafidasiz. Kechasi bitta o'yinchining narsalarini o'g'irlaysiz — u o'sha kechasi harakat qila olmaydi.",
        "Komissar yoki Doktorga o'xshagan odamni band qiling.",
        "🥷 O'g'ri kimningdir derazasidan ichkariga mo'raladi...",
    ),
    "pirate": Role(
        "pirate", "Qaroqchi", "🏴‍☠️", MAFIA, "rob",
        "Mafiya tarafidagi alohida qotilsiz. Har kechasi mafiyadan tashqari o'zingiz ham bittadan o'ldirasiz.",
        "Mafiya tanlagan odamdan boshqasini tanlang — shunda ikki kishi yo'qoladi.",
        "🏴‍☠️ Qaroqchi kimningdir eshigini taqillatdi...",
    ),
    # ------------------------------------------------------------ yolg'izlar
    "maniac": Role(
        "maniac", "Manyak", "🔪", SOLO, "mkill",
        "Hech kimning tarafida emassiz. Har kechasi bittadan o'ldirasiz. Oxirida yolg'iz qolsangiz — g'alaba sizniki.",
        "Mafiya va tinch aholi bir-birini yo'q qilishiga yordam bering.",
        "🔪 Manyak pichog'ini qayradi...",
    ),
    "jester": Role(
        "jester", "Masxaraboz", "🤡", SOLO, None,
        "Maqsadingiz — kunduzi ovoz bilan osilish! Shunda alohida g'alaba olasiz.",
        "O'zingizni shubhali tuting, lekin juda ochiq emas.",
    ),
}

# Tinch aholi va yolg'iz rollar: (kerakli minimal o'yinchilar soni, rol). Rollar o'zi qo'shiladi.
SPECIAL_ORDER = [
    (4, "kom"), (4, "doc"), (6, "lover"), (7, "bum"), (8, "maniac"), (9, "serj"),
    (11, "guard"), (12, "lucky"), (13, "sniper"), (14, "kami"), (15, "jester"),
    (16, "walker"), (17, "archer"), (18, "prof"), (20, "kom"),
]
# Mafiya o'rinlari shu tartibda to'ldiriladi: (kerakli o'yinchilar soni, rol)
MAFIA_ORDER = [(10, "lawyer"), (13, "spy"), (16, "thief"), (20, "pirate")]

ACTION_KINDS = {
    "kill": ["kill"], "kom": ["check", "shoot"], "heal": ["heal"], "block": ["block"],
    "protect": ["protect"], "visit": ["visit"], "mkill": ["mkill"], "spy": ["spy"], "steal": ["steal"],
    "rob": ["rob"], "guard": ["guard"], "track": ["track"], "snipe": ["snipe"], "trap": ["trap"], "gift": ["gift"],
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
    "spy": ("🦇", "Ayg'oqchilik", "Kimning rolini bilib olamiz?"),
    "steal": ("🥷", "O'g'irlash", "Kimning narsalarini o'g'irlaymiz?"),
    "rob": ("🏴‍☠️", "Bosqin", "Kimning uyiga bostirib kiramiz?"),
    "guard": ("💂", "Qo'riqlash", "Kimni qo'riqlaymiz?"),
    "track": ("🚶", "Kuzatish", "Kimning ortidan yuramiz?"),
    "snipe": ("🎯", "Otish", "Yagona o'qni kimga uzamiz?"),
    "trap": ("🏹", "Poylash", "Qaysi uyni poylaymiz?"),
    "gift": ("🧪", "Sirli quti", "Sirli qutini kimga beramiz?"),
}

# Har bir tomon uchun "kim o'ldirdi" matni
KILLER_NAMES = {
    "mafia": "🤵 Mafiya", "maniac": "🔪 Manyak", "kom": "🕵️ Komissar", "kami": "💣 Kamikadze portlashi",
    "pirate": "🏴‍☠️ Qaroqchi", "sniper": "🎯 Snayper", "archer": "🏹 Kamonchi",
}


def mafia_count(n: int) -> int:
    return max(1, int(n / 4 + 0.5))


# Har doim bo'ladigan, o'chirib bo'lmaydigan rollar
LOCKED_ROLES = {"civ", "don", "mafia"}
# Admin guruhda yoqib-o'chira oladigan rollar (tartib bilan)
TOGGLE_ROLES = [r for r in ROLES if r not in LOCKED_ROLES]
# O'yinchi "Aktiv rol" sifatida tanlay oladigan rollar
PICKABLE_ROLES = [r for r in ROLES if r != "civ"]


def distribute(n: int, disabled: frozenset | set = frozenset(),
               forced: frozenset | set = frozenset()) -> list[str]:
    """n ta o'yinchi uchun rollar ro'yxati (aralashtirilmagan).

    Rollar o'yinchi ko'payganda o'zi qo'shiladi.
    `disabled` — admin o'chirgan rollar: mafiya roli oddiy Mafiyaga, boshqalari Tinch aholiga almashadi.
    `forced` — admin "doim bo'lsin" qilgan rollar: o'yinchi soni kam bo'lsa ham qo'shiladi
    (mafiya rollari mafiya o'rinlari doirasida, boshqalari bo'sh o'rinlar doirasida).
    """
    off = set(disabled) - LOCKED_ROLES
    add = set(forced) - LOCKED_ROLES - off
    m = mafia_count(n)
    roles = ["don"]
    for _need, r in MAFIA_ORDER:
        if r in add and len(roles) < m:
            roles.append(r)
    for need, r in MAFIA_ORDER:
        if n >= need and len(roles) < m and r not in off and r not in roles:
            roles.append(r)
    roles += ["mafia"] * (m - len(roles))
    placed = set()
    for _need, r in SPECIAL_ORDER:
        if r in add and r not in placed and len(roles) < n:
            roles.append(r)
            placed.add(r)
    for need, r in SPECIAL_ORDER:
        if n >= need and len(roles) < n and r not in off:
            if r in placed:  # majburiy qo'shilgani shu o'rinni egallagan
                placed.discard(r)
                continue
            roles.append(r)
    roles += ["civ"] * (n - len(roles))
    return roles[:n]


def parse_roles(csv: str | None) -> set[str]:
    return {r for r in (csv or "").split(",") if r in ROLES and r not in LOCKED_ROLES}


def cycle_role(key: str, off: set, add: set) -> tuple[set, set, str]:
    """Rol holatini almashtiradi: avtomatik → doim bo'lsin → o'chirilgan → avtomatik."""
    off, add = set(off), set(add)
    r = ROLES[key]
    if key in off:
        off.discard(key)
        msg = f"✅ {r.emoji} {r.name}: avtomatik"
    elif key in add:
        add.discard(key)
        off.add(key)
        msg = f"❌ {r.emoji} {r.name}: o'chirildi"
    else:
        add.add(key)
        msg = f"➕ {r.emoji} {r.name}: doim bo'ladi"
    return off, add, msg


def role_min_players() -> dict[str, int]:
    """Har bir rol nechta o'yinchidan boshlab paydo bo'ladi (mini ilova uchun)."""
    res = {"civ": 4, "don": 4, "mafia": 6}
    for need, r in SPECIAL_ORDER + MAFIA_ORDER:
        res.setdefault(r, need)
    return res
