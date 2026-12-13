# 🎭 Mafia Telegram bot + mini ilova

ERKINOV loyihasi. Guruhda va mini ilovada o'ynaladigan Mafia o'yini: rollar, tun va kun, ovoz berish, umumiy va jamoaviy rejim, yangi o'yinchilarga o'rgatish, do'kon, klanlar va reyting.

## Imkoniyatlar

**Guruhda o'yin**
- `/game` buyrug'i ro'yxatni ochadi. «🎮 Qo'shilish» tugmasi botni ochadi va o'yinchini ro'yxatga yozadi. Ro'yxat xabari qadab qo'yiladi, vaqt tugaganda o'yin o'zi boshlanadi.
- Tunda harakat shaxsiy chatda tugmalar orqali qilinadi. Kunduzi muhokama bo'ladi, keyin botda ovoz beriladi va guruhda 👍/👎 bilan tasdiqlanadi.
- O'lgan o'yinchi bitta "so'nggi so'z" yoza oladi. Jimlik rejimida o'liklar va tunda yozilgan xabarlar o'chiriladi.
- Mafiya kechasi bot orqali yashirin yozishadi. Jamoaviy rejimda partydagi do'stlar ham o'zaro yozisha oladi.
- `/settings` (adminlar uchun): vaqtlar, eng kam o'yinchi soni, buyumlar, jimlik, **🤝 jamoaviy rejim**.

**Rollar (21 ta)** — o'yinchilar soniga qarab avtomatik qo'shiladi
- Tinch aholi tomoni: Tinch aholi, Komissar (20+ da 2 ta), Serjant, Doktor, Ma'shuqa, Daydi, Qo'riqchi, Kezuvchi, Snayper, Kamonchi, Professor, Kamikadze, Omadli
- Mafiya tomoni: Don, Mafiya, Advokat, Ayg'oqchi, O'g'ri, Qaroqchi
- Yolg'iz rollar: Manyak, Masxaraboz
- **Admin rollarni tanlaydi:** `/settings` → 🎭 Rollar — har bir rolni yoqib-o'chirish (Don, Mafiya, Tinch aholi doim bor).
- **O'yinchi o'z rolini tanlaydi:** do'kondagi 🎭 Aktiv rol (500$ yoki 3💎) — rol o'yinda bo'lsa, shu o'yinchiga tushadi, bo'lmasa keyingi o'yinga saqlanadi.

**Guruh e'lonlari (Aces uslubida):** har bosqich rasm bilan, «Botga o'tish» tugmasi, tungi rol harakatlari ("🔪 Manyak pichog'ini qayradi..."), kim kim tomonidan o'ldirilgani, har kuni qolgan rollar hisobi, o'yin vaqti. `/chaqir` — guruh a'zolarini o'yinga chaqirish.

**Rejimlar**
- **Umumiy:** klassik o'yin, har kim o'zi uchun.
- **Jamoaviy:** `/party` orqali 2–4 kishilik jamoa tuziladi. Jamoa a'zolari doim **bir tomonda** bo'ladi: yo hammasi tinch aholi, yo hammasi mafiya. Ular kechasi o'zaro yozishadi va ilovada 🤝 belgisi bilan ko'rinadi.
- **Klanlar:** doimiy jamoa. A'zolar g'alabasi klanga ochko beradi. Klan reytingi bor, `/k` buyrug'i bilan klan chatiga yoziladi.

**Yangi o'yinchilarga o'rgatish**
- Yangi foydalanuvchidan /start bosganda "Mafiani bilasizmi?" deb so'raladi. Bilmaganlarga 7 sahifali dars va kichik sinov ko'rsatiladi (oxirida +150$ sovg'a). Biladiganlar "Ha, bilaman" ni bosib o'tkazib yuboradi.
- Dastlabki 3 o'yinda bot har bosqichda 💡 maslahat beradi: rol nima qiladi, kimni tanlash foydali, qanday ovoz beriladi. Maslahatlarni profilda o'chirib qo'yish mumkin.
- Mini ilovada **🤖 Mashq o'yini** bor: botlar bilan xavfsiz o'ynab, hammasini amalda ko'rasiz.

**Mini ilova** (bot bilan bitta serverda ishlaydi, ngrok kerak emas)
- 🎮 O'yin bo'limi: mashq o'yini, ochiq xonalar, xona yaratish (ochiq yoki yopiq, umumiy yoki jamoaviy), kod bilan kirish, party.
- **Jonli o'yin ekrani:** bosqich, taymer, rolingiz, "hozir nima qilish kerak" degan yordamchi matn, o'yinchilar kartalari, ovozlar soni, chat va voqealar. Bu ekran guruh o'yinida ham ishlaydi: tungi harakat va ovozni ilovadan ham qilish mumkin.
- Profil, inventar, klan, do'kon (Himoya, Hujjat, sirli sandiq, almashtirish), ⭐ Stars bilan olmos sotib olish, reyting, rollar va dars.

**Admin** (`/admin`): statistika, barcha foydalanuvchilarga xabar tarqatish, majburiy obuna kanallari. Qo'shimcha buyruqlar: `/give ID summa [olmos]`, `/ban ID`, `/unban ID`.

## Lokal ishga tushirish

```bash
pip install -r requirements.txt
cp .env.example .env      # BOT_TOKEN va ADMIN_IDS ni yozing
python -m app.main
```
DATABASE_URL bo'sh qolsa, SQLite ishlatiladi (`mafia.db`). Mini ilova `http://localhost:8080` da ochiladi, lekin Telegram ichida ishlashi uchun unga **https** manzil kerak (pastga qarang).

## Render'ga joylash (tavsiya)

1. Kodni GitHub'ga yuklang.
2. Render → **New → Blueprint** → repozitoriyni tanlang. `render.yaml` o'zi web service va PostgreSQL bazasini yaratadi.
3. Environment bo'limida quyidagilarni kiriting:
   - `BOT_TOKEN`: @BotFather bergan token
   - `ADMIN_IDS`: masalan `7767793495`
   - `WEBAPP_URL`: Render bergan manzil, masalan `https://mafia-bot.onrender.com`
4. Deploy tugagach, botga /start yozing. Pastdagi «🎮 O'ynash» menyu tugmasi o'zi o'rnatiladi.
5. @BotFather sozlamalari:
   - `/setinline` kerak emas.
   - `/setjoingroups` → Enable.
   - `/setprivacy` → **Disable**. Bu jimlik rejimida xabarlarni o'chirish uchun kerak.
   - Agar `t.me/BOT?startapp` havolasini ham ishlatmoqchi bo'lsangiz, `/newapp` bilan mini ilova qo'shing.

> ⚠️ Render'ning bepul tarifida server 15 daqiqa harakatsiz qolsa "uxlab qoladi" va bot javob bermay qo'yadi. Doimiy ishlashi uchun **Starter** tarifi ($7/oy) yoki Railway kerak bo'ladi.

**Railway:** New Project → GitHub repo → PostgreSQL qo'shing. Keyin `BOT_TOKEN`, `ADMIN_IDS` va `WEBAPP_URL` ni kiriting (`WEBAPP_URL` uchun Settings → Networking → Generate Domain). Start buyrug'i `Procfile` dan olinadi.

## Guruhga ulash
1. Botni guruhga qo'shing va **admin** qiling. Kerakli huquqlar: xabarlarni o'chirish, xabarlarni qadash.
2. `/game` yozing. O'yinchilar «Qo'shilish» tugmasini bosadi.
3. Jamoaviy rejim kerak bo'lsa: `/settings` → 🤝 Jamoaviy rejim ✅.

## Tuzilma
```
app/
  main.py            — bot + web server
  config.py, db.py   — sozlamalar, baza (SQLAlchemy async)
  texts.py, keyboards.py
  transport.py       — dvigatel ↔ Telegram
  middlewares.py     — majburiy obuna
  game/engine.py     — o'yin dvigateli (rollar, tun/kun, jamoaviy rejim)
  game/roles.py      — rollar va ularni taqsimlash
  game/manager.py    — o'yinlar, xonalar, partylar, mukofotlar
  game/ai.py         — mashq o'yini botlari
  handlers/          — user, group, game, admin, payments
  web/server.py      — mini ilova API
  web/static/index.html — mini ilova
```
