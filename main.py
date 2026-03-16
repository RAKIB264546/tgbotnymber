# Required Libraries:
# pip install python-telegram-bot==20.5 requests

import requests
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

# ---------------- CONFIG ----------------

MNIT_API_KEY = "M_A3UHBXYCV"
TELEGRAM_BOT_TOKEN = "8620135721:AAGnDRZwdjt07qLjwL7FHRxTOEbg_jVTpyA"

BASE_URL = "https://x.mnitnetwork.com"

CHECK_INTERVAL = 3

GROUP_ID = -1002845465196   # <-- এখানে আপনার Telegram Group ID বসান

# ----------------------------------------

user_data = {}

# ================= START COMMAND =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user

    keyboard = [
        [InlineKeyboardButton("📥 Get Numbers", callback_data="get_numbers")]
    ]

    text = f"""
👋 Hello {user.first_name}

I can generate numbers and automatically deliver OTP.

Click below to start.
"""

    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ================= BUTTON HANDLER =================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    if query.data == "get_numbers":

        await query.message.reply_text(
            "Send number range\nExample:\n`23276345XXX`",
            parse_mode="Markdown"
        )

    elif query.data == "same_range":

        user_id = query.from_user.id

        if user_id in user_data:

            number_range = user_data[user_id]["range"]

            await get_numbers(query.message, context, number_range)

        else:

            await query.message.reply_text("No previous range found.")


# ================= RANGE INPUT =================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = update.message.text.strip()

    if re.match(r'^\d+X+$', text, re.IGNORECASE):

        await get_numbers(update.message, context, text)

    else:

        await update.message.reply_text(
            "Invalid format\nExample:\n`23276345XXX`",
            parse_mode="Markdown"
        )


# ================= GET NUMBERS =================

async def get_numbers(message, context, number_range):

    user_id = message.chat.id

    detected = re.sub(r'X*$', '', number_range)

    processing = await message.reply_text(
        f"🔍 Range Detected\n`{detected}`\n\nGetting numbers...",
        parse_mode="Markdown"
    )

    numbers = []

    for _ in range(2):

        num = allocate_number(number_range)

        if num:

            clean = num.replace("+", "")

            numbers.append(clean)

    if not numbers:

        await processing.edit_text("❌ No numbers available")
        return

    user_data[user_id] = {
        "range": number_range,
        "numbers": numbers,
        "last_otps": set()
    }

    text = ""

    for n in numbers:

        text += f"🇸🇱 SL `{n}` 🟢\n"

    text += f"\nRange: `{number_range}`"

    keyboard = [
        [InlineKeyboardButton("Same Range", callback_data="same_range")]
    ]

    await processing.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ================= ALLOCATE NUMBER =================

def allocate_number(number_range):

    try:

        resp = requests.post(
            f"{BASE_URL}/mapi/v1/public/getnum/number",
            headers={
                "mapikey": MNIT_API_KEY,
                "Content-Type": "application/json"
            },
            json={
                "range": number_range,
                "is_national": False,
                "remove_plus": False
            },
            timeout=15
        )

        data = resp.json()

        if data["meta"]["code"] == 200:

            return data["data"]["copy"]

    except Exception as e:

        print("Allocate Error:", e)

    return None


# ================= GET OTP LIST =================

def get_recent_otps():

    try:

        resp = requests.get(
            f"{BASE_URL}/mapi/v1/public/numsuccess/info",
            headers={"mapikey": MNIT_API_KEY},
            timeout=10
        )

        data = resp.json()

        if data["meta"]["code"] == 200:

            return data["data"]["otps"]

    except Exception as e:

        print("OTP Fetch Error:", e)

    return []


# ================= OTP MONITOR =================

async def monitor_otps(context: ContextTypes.DEFAULT_TYPE):

    otps = get_recent_otps()

    if not otps:
        return

    for user_id, info in user_data.items():

        numbers = info["numbers"]

        for otp_data in otps:

            otp_id = otp_data.get("nid")

            if otp_id in info["last_otps"]:
                continue

            number = otp_data.get("number", "").replace("+", "")

            if number in numbers:

                otp_text = otp_data.get("otp", "")
                time = otp_data.get("created_at", "")

                msg = f"""
🔔 OTP RECEIVED

📱 Number : `{number}`
💬 Message : `{otp_text}`
⏰ Time : {time}
"""

                try:

                    await context.bot.send_message(
                        chat_id=user_id,
                        text=msg,
                        parse_mode="Markdown"
                    )

                    if GROUP_ID != -1000000000000:

                        await context.bot.send_message(
                            chat_id=GROUP_ID,
                            text=msg,
                            parse_mode="Markdown"
                        )

                    info["last_otps"].add(otp_id)

                except Exception as e:

                    print("Send OTP Error:", e)


# ================= MAIN =================

def main():

    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(CallbackQueryHandler(button_handler))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    app.job_queue.run_repeating(
        monitor_otps,
        interval=CHECK_INTERVAL,
        first=5
    )

    print("BOT RUNNING...")

    app.run_polling()


if __name__ == "__main__":
    main()
