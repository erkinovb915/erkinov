"""Bot matnlari (o'zbek tilida)."""
from .game.roles import ROLES, TEAM_NAMES

BTN_PLAY = "🎮 O'ynash"
BTN_PROFILE = "👤 Profil"
BTN_SHOP = "🛒 Do'kon"
BTN_TOP = "🏆 Reyting"
BTN_GUIDE = "📖 Qo'llanma"
BTN_LEARN = "🎓 O'rganish"
BTN_GROUP = "👥 Guruhda o'ynash"
BTN_CHAT = "💬 Chat"
ROLES_HELP = (
    "🎭 <b>O'yindagi rollar</b>\n"
    "Rolni bosganda holati almashadi:\n"
    "✅ — avtomatik (qavsdagi o'yinchi sonidan boshlab o'zi qo'shiladi)\n"
    "➕ — doim bo'lsin (o'yinchi kam bo'lsa ham qo'shiladi)\n"
    "❌ — o'chirilgan (umuman chiqmaydi)\n\n"
    "Don, Mafiya va Tinch aholi doim bo'ladi. Mafiya rollari mafiya o'rinlariga sig'gancha qo'shiladi."
)

MENU_BUTTONS = {BTN_PLAY, BTN_PROFILE, BTN_SHOP, BTN_TOP, BTN_GUIDE, BTN_LEARN, BTN_GROUP, BTN_CHAT}

WELCOME_NEW = (
    "🎭 <b>Mafia</b> o'yiniga xush kelibsiz, {name}!\n\n"
    "Bu yerda do'stlaringiz bilan guruhda yoki mini ilovada Mafia o'ynaysiz: "
    "umumiy xonalarda, o'z jamoangiz bilan yoki botlar bilan mashq qilib.\n\n"
    "Avval bir savol: <b>Mafia o'yinini bilasizmi?</b>"
)

WELCOME_BACK = "🎭 Qaytganingizdan xursandmiz, {name}! Quyidagi menyudan tanlang 👇"

TUTORIAL = [
    ("🎭 Mafia nima?",
     "Tasavvur qiling: kichik shahar. Uning ichida <b>yashirin mafiya</b> bor.\n\n"
     "• 👨‍🌾 <b>Tinch aholi</b> mafiyani topib, shahardan haydashi kerak.\n"
     "• 🤵 <b>Mafiya</b> esa yashirinib, hammani birma-bir yo'q qilmoqchi.\n\n"
     "Kim kimligini hech kim bilmaydi — mana shu o'yinning qiziq joyi!"),
    ("🃏 Sizning rolingiz",
     "O'yin boshlanganda bot sizga <b>shaxsiy xabarda</b> rolingizni yuboradi.\n\n"
     "Rolingizni <b>hech kimga aytmang</b>! Ayniqsa mafiya bo'lsangiz 😉\n\n"
     "Mafiya a'zolari bir-birini taniydi va kechasi bot orqali yashirin gaplasha oladi."),
    ("🌙 Tun",
     "Har bir davra tundan boshlanadi. Shahar uxlaydi, faqat maxsus rollar uyg'oq:\n\n"
     "• 🤵 Mafiya — kimnidir o'ldiradi\n"
     "• 👨‍⚕️ Doktor — kimnidir davolaydi\n"
     "• 🕵️ Komissar — kimnidir tekshiradi yoki otadi\n\n"
     "Agar sizda tungi harakat bo'lsa, bot tugmalar yuboradi — shunchaki odamni tanlaysiz. Qolganlar kutadi."),
    ("☀️ Kun",
     "Tong otganda bot kechasi kim o'lganini va uning rolini e'lon qiladi.\n\n"
     "Keyin hamma guruhda (yoki ilova chatida) <b>muhokama qiladi</b>: kim shubhali? kim yolg'on gapiryapti?\n\n"
     "💀 O'lganlar gapirmaydi — faqat bitta so'nggi so'z yozishi mumkin."),
    ("🗳 Ovoz berish",
     "Muhokamadan keyin har kim botda bitta odamga ovoz beradi.\n\n"
     "Eng ko'p ovoz olgan o'yinchi bo'yicha hamma 👍 yoki 👎 bosadi. "
     "Ko'pchilik rozi bo'lsa — u o'yindan chiqadi va roli ochiladi.\n\n"
     "Bilmasangiz — «O'tkazib yuborish»ni bossangiz ham bo'ladi."),
    ("🏆 Kim yutadi?",
     "• 🏙 <b>Tinch aholi</b> — barcha mafiya va Manyak o'yindan chiqsa.\n"
     "• 🤵 <b>Mafiya</b> — mafiyalar soni qolganlar soniga teng bo'lsa.\n"
     "• 🔪 <b>Manyak</b> — oxirida yolg'iz (yoki bitta odam bilan) qolsa.\n\n"
     "G'alaba uchun 💵 pul va ⭐️ reyting olasiz. Pulga do'kondan 🛡 Himoya va 📁 Hujjat sotib olasiz."),
    ("🚀 Qanday boshlash mumkin?",
     "1️⃣ <b>Guruhda:</b> botni guruhga qo'shing, admin qiling va /game yozing. Hamma «Qo'shilish» tugmasini bosadi.\n\n"
     "2️⃣ <b>Mini ilovada:</b> «🎮 O'ynash» tugmasi — umumiy xonalar, do'stlar bilan jamoa xonasi (kod orqali) yoki botlar bilan mashq.\n\n"
     "Eng yaxshi boshlanish — <b>🤖 Mashq o'yini</b>: botlar bilan o'ynab, hammasini amalda ko'rasiz."),
]

QUIZ = [
    ("Kechasi kim o'ldiradi?", ["🤵 Mafiya", "👨‍⚕️ Doktor", "👨‍🌾 Tinch aholi"], 0),
    ("Rolingizni boshqalarga aytish kerakmi?", ["Ha, hammaga", "Yo'q, sir saqlanadi"], 1),
    ("Doktor nima qiladi?", ["Odamni tekshiradi", "Odamni o'limdan qutqaradi", "Odamni o'ldiradi"], 1),
]

RULES = (
    "📖 <b>Mafia qoidalari</b>\n\n"
    "1. O'yin boshida har kim yashirin rol oladi (shaxsiy xabarda).\n"
    "2. 🌙 <b>Tun</b>: maxsus rollar botdagi tugmalar orqali harakat qiladi.\n"
    "3. ☀️ <b>Kun</b>: kim o'lgani e'lon qilinadi, hamma muhokama qiladi.\n"
    "4. 🗳 <b>Ovoz</b>: eng ko'p ovoz olgan bo'yicha 👍/👎 — ko'pchilik rozi bo'lsa, u chiqadi.\n"
    "5. 💀 O'lganlar gapirmaydi (bitta so'nggi so'zdan tashqari).\n"
    "6. 😴 Ketma-ket 3 marta harakat qilmagan o'yinchi o'yindan chiqariladi.\n\n"
    "🏆 Tinch aholi — mafiya va Manyak yo'q bo'lsa yutadi. Mafiya — soni qolganlarga teng bo'lsa yutadi.\n\n"
    "Rollar ro'yxati: /roles"
)


def roles_text() -> str:
    parts = ["🎭 <b>Rollar</b>\n"]
    for team in ("town", "mafia", "solo"):
        parts.append(f"\n<b>— {TEAM_NAMES[team]} —</b>")
        for r in ROLES.values():
            if r.team == team:
                parts.append(f"{r.emoji} <b>{r.name}</b> — {r.desc}")
    parts.append("\nRollar o'yinchilar soniga qarab qo'shiladi: 4 kishidan Komissar va Doktor, "
                 "6 dan Ma'shuqa, 7 dan Daydi, 8 dan Manyak va h.k.")
    return "\n".join(parts)


NIGHT_PROMPTS = {
    "kill": "🔫 <b>Mafiya vaqti!</b> Kimni o'ldiramiz?\n(Don tanlovi hal qiluvchi. Mafiyadoshlaringizga shu yerga yozib xabar yuborishingiz mumkin.)",
    "kom": "🕵️ <b>Komissar</b>, bu kecha nima qilamiz?",
    "heal": "👨‍⚕️ <b>Doktor</b>, kimni davolaymiz?",
    "block": "💃 <b>Ma'shuqa</b>, bu kecha kimning yoniga boramiz?",
    "protect": "👨‍💼 <b>Advokat</b>, qaysi mafiyani himoya qilamiz?",
    "visit": "🧙 <b>Daydi</b>, kimning uyi yonida tunaymiz?",
    "mkill": "🔪 <b>Manyak</b>, navbatdagi qurbon kim?",
    "spy": "🦇 <b>Ayg'oqchi</b>, kimning rolini bilib olamiz? Natija butun mafiyaga boradi.",
    "steal": "🥷 <b>O'g'ri</b>, kimning narsalarini o'g'irlaymiz? U bu kecha harakat qila olmaydi.",
    "rob": "🏴‍☠️ <b>Qaroqchi</b>, kimning uyiga bostirib kiramiz?",
    "guard": "💂 <b>Qo'riqchi</b>, bu kecha kimni qo'riqlaymiz? Hujum bo'lsa, o'q sizga tegadi.",
    "track": "🚶 <b>Kezuvchi</b>, kimning ortidan yuramiz?",
    "snipe": "🎯 <b>Snayper</b>, yagona o'qingizni hozir uzasizmi? Kerak bo'lmasa — hech kimni tanlamang.",
    "trap": "🏹 <b>Kamonchi</b>, qaysi uyni poylaymiz? U yerga kelgan qotil halok bo'ladi.",
    "gift": "🧪 <b>Professor</b>, sirli qutini kimga beramiz?",
}


COMMANDS_HELP = (
    "⌨️ <b>Buyruqlar</b>\n"
    "<b>Guruhda:</b> /game — ro'yxat ochish, /start — darhol boshlash, /extend — +30 soniya, "
    "/leave — chiqish, /chaqir — a'zolarni o'yinga chaqirish (admin), /stop — to'xtatish (admin), "
    "/settings — sozlamalar (admin), /top\n"
    "<b>Botda:</b> /profile, /shop, /bonus, /party — do'stlar jamoasi, /clan — klan, /k — klan chati, "
    "/top, /roles, /learn — dars, /app — mini ilova"
)

TITLES = [(0, "🐣 Yangi kelgan"), (50, "🙂 Shahar aholisi"), (150, "🔎 Tergovchi"), (400, "🎩 Tajribali"),
          (800, "🦅 Ustoz"), (1500, "👑 Afsona")]


def title_for(rating: int) -> str:
    t = TITLES[0][1]
    for need, name in TITLES:
        if rating >= need:
            t = name
    return t
