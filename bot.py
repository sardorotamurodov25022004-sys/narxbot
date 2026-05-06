import re
import sqlite3
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = "8778161196:AAGH4S3zUJlG70oBttWdp1hD69NJXRRPJOA"
ADMIN_ID = 1897170031

DB = "narxbot.db"
TZ = ZoneInfo("Asia/Tashkent")

keyboard = [
    ["💱 Valyuta", "🪙 Oltin"],
    ["⛽ Energiya", "📈 Bugungi holat"],
    ["ℹ️ Bot haqida"]
]

reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def db():
    return sqlite3.connect(DB)


def init_db():
    conn = db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        joined_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS prices (
        key TEXT PRIMARY KEY,
        value REAL
    )
    """)

    conn.commit()
    conn.close()


def save_user(update: Update):
    user = update.effective_user

    conn = db()
    cur = conn.cursor()

    cur.execute("""
    INSERT OR IGNORE INTO users
    (user_id, username, first_name, joined_at)
    VALUES (?, ?, ?, ?)
    """, (
        user.id,
        user.username or "",
        user.first_name or "",
        datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()


def get_old_price(key):
    conn = db()
    cur = conn.cursor()

    cur.execute("SELECT value FROM prices WHERE key = ?", (key,))

    row = cur.fetchone()

    conn.close()

    return row[0] if row else None


def save_price(key, value):
    conn = db()
    cur = conn.cursor()

    cur.execute(
        "INSERT OR REPLACE INTO prices (key, value) VALUES (?, ?)",
        (key, float(value))
    )

    conn.commit()
    conn.close()


def change_text(key, new_value):
    old = get_old_price(key)

    if old is None:
        save_price(key, new_value)
        return "➖ Birinchi ma’lumot"

    diff = new_value - old

    save_price(key, new_value)

    if diff > 0:
        return f"📈 +{diff:,.2f} so‘m"

    elif diff < 0:
        return f"📉 {diff:,.2f} so‘m"

    else:
        return "➖ O‘zgarish yo‘q"


def get_currency():
    url = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/"

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()

    data = response.json()

    rates = {}
    dates = {}

    for item in data:
        if item.get("Ccy") in ["USD", "EUR", "RUB"]:
            rates[item["Ccy"]] = float(item["Rate"])
            dates[item["Ccy"]] = item["Date"]

    return rates, dates


def clean_number(text):
    return int(re.sub(r"[^\d]", "", text))


def get_gold():
    url = "https://cbu.uz/uz/banknotes-coins/gold-bars/prices/"

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()

    html = response.text

    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)

    match = re.search(
        r"5\s*gramm\s+([\d\s]+)\s*so",
        text,
        re.IGNORECASE
    )

    if not match:
        return None

    price_5g = clean_number(match.group(1))

    price_999 = price_5g / 5
    price_585 = price_999 * 0.585

    return price_999, price_585, price_5g


def get_energy():
    return {
        "ai92": "10 800 so‘m / litr",
        "ai95": "13 000 so‘m / litr",
        "gas": "650 so‘m / m³",
        "metan": "5 200 so‘m / m³ gacha",
        "electric": "600 so‘m / kWh"
    }


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    text = """
🇺🇿 Narx Bot ga xush kelibsiz!

📊 O‘zbekiston bo‘yicha:
💱 Valyuta kurslari
🪙 Oltin narxlari
⛽ Energiya narxlarini ko‘rishingiz mumkin.

👇 Kerakli bo‘limni tanlang:
"""

    await update.message.reply_text(
        text,
        reply_markup=reply_markup
    )


async def valyuta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    try:
        rates, dates = get_currency()

        usd_ch = change_text("USD", rates["USD"])
        eur_ch = change_text("EUR", rates["EUR"])
        rub_ch = change_text("RUB", rates["RUB"])

        msg = f"""
💱 Valyuta kurslari

💵 USD: {rates['USD']:,.2f} so‘m
{usd_ch}

💶 EUR: {rates['EUR']:,.2f} so‘m
{eur_ch}

🇷🇺 RUB: {rates['RUB']:,.2f} so‘m
{rub_ch}

📅 Sana: {dates['USD']}

🏦 Markaziy bank:
https://cbu.uz/

@osonnarx_bot
"""

    except:
        msg = """
❌ Valyuta ma’lumotini olishda xatolik bo‘ldi.

Birozdan keyin qayta urinib ko‘ring.
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


async def oltin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    try:
        gold = get_gold()

        if gold is None:
            msg = """
❌ Oltin narxini olishda xatolik bo‘ldi.

Birozdan keyin qayta urinib ko‘ring.
"""
        else:
            gold999, gold585, gold5g = gold
            gold_ch = change_text("GOLD999", gold999)

            msg = f"""
🪙 Oltin narxi

🥇 999 prob: {gold999:,.0f} so‘m / g
{gold_ch}

🥇 585 prob: {gold585:,.0f} so‘m / g

📦 5 gramm quyma: {gold5g:,.0f} so‘m

🏦 Markaziy bank:
https://cbu.uz/

@osonnarx_bot
"""

    except:
        msg = """
❌ Oltin ma’lumotini olishda xatolik bo‘ldi.

Birozdan keyin qayta urinib ko‘ring.
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


async def energiya(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    e = get_energy()

    msg = f"""
⛽ Energiya narxlari

🚗 AI-92: {e['ai92']}
🚙 AI-95: {e['ai95']}

🔥 Tabiiy gaz: {e['gas']}
🔵 Metan gaz: {e['metan']}

⚡ Elektr energiyasi: {e['electric']}

📌 Izoh: benzin va metan narxlari hudud va AYOQSHga qarab farq qilishi mumkin.

@osonnarx_bot
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


async def holat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    try:
        rates, dates = get_currency()
        e = get_energy()

        gold_text = "olinmadi"

        try:
            gold = get_gold()
            if gold:
                gold999, gold585, gold5g = gold
                gold_text = f"{gold999:,.0f} so‘m / g"
        except:
            gold_text = "olinmadi"

        msg = f"""
📈 Bugungi holat

💵 USD: {rates['USD']:,.2f} so‘m
💶 EUR: {rates['EUR']:,.2f} so‘m
🇷🇺 RUB: {rates['RUB']:,.2f} so‘m

🪙 Oltin 999: {gold_text}

🚗 AI-92: {e['ai92']}
🚙 AI-95: {e['ai95']}
🔥 Gaz: {e['gas']}
🔵 Metan: {e['metan']}
⚡ Elektr: {e['electric']}

📅 Sana: {dates['USD']}

🏦 Markaziy bank:
https://cbu.uz/

@osonnarx_bot
"""

    except:
        msg = """
❌ Bugungi holatni olishda xatolik bo‘ldi.

Birozdan keyin qayta urinib ko‘ring.
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update)

    msg = """
ℹ️ Narx Bot haqida

🇺🇿 Narx Bot — O‘zbekiston uchun kundalik narxlarni ko‘rsatadigan Telegram bot.

Bot orqali:
💱 Valyuta kurslari
🪙 Oltin narxlari
⛽ Benzin, gaz, metan va elektr narxlarini ko‘rishingiz mumkin.

🔗 @osonnarx_bot
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


def is_admin(update: Update):
    return update.effective_user.id == ADMIN_ID


async def adminstats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text(
            "⛔ Siz admin emassiz.",
            reply_markup=reply_markup
        )
        return

    conn = db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    conn.close()

    msg = f"""
🔐 Admin statistika

👥 Jami foydalanuvchilar: {total_users}

@osonnarx_bot
"""

    await update.message.reply_text(
        msg,
        reply_markup=reply_markup
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == "💱 Valyuta":
        await valyuta(update, context)

    elif text == "🪙 Oltin":
        await oltin(update, context)

    elif text == "⛽ Energiya":
        await energiya(update, context)

    elif text == "📈 Bugungi holat":
        await holat(update, context)

    elif text == "ℹ️ Bot haqida":
        await about(update, context)

    else:
        await update.message.reply_text(
            "❌ Iltimos, pastdagi tugmalardan foydalaning.",
            reply_markup=reply_markup
        )


init_db()

app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("valyuta", valyuta))
app.add_handler(CommandHandler("oltin", oltin))
app.add_handler(CommandHandler("energiya", energiya))
app.add_handler(CommandHandler("holat", holat))
app.add_handler(CommandHandler("about", about))
app.add_handler(CommandHandler("adminstats", adminstats))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, buttons))

print("Narx Bot ishga tushdi...")

app.run_polling()
