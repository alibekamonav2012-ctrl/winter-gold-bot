

import os
import sqlite3

from telegram import (
    Update, ReplyKeyboardMarkup,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

ADMIN_ID = 8510722085
HELP = "@RayzeR5"

GOLD_PRICE = 110
MIN_DEPOSIT = 11000

TOKEN = os.getenv("BOT_TOKEN")
PAYMENT_CARD = os.getenv("PAYMENT_CARD")
CARD_NAME = os.getenv("CARD_NAME")

DB = "winter_gold.db"

MENU = ReplyKeyboardMarkup(
    [
        ["🪙 Gold sotib olish", "💳 Balans to‘ldirish"],
        ["💰 Mening balansim", "📦 Mening buyurtmalarim"],
        ["☎️ Yordam"]
    ],
    resize_keyboard=True
)


def connect():
    return sqlite3.connect(DB)


def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance INTEGER DEFAULT 0
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount INTEGER,
                status TEXT DEFAULT 'pending'
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                gold INTEGER,
                cost INTEGER,
                status TEXT DEFAULT 'pending'
            )
        """)


def register(user):
    with connect() as con:
        con.execute("""
            INSERT OR IGNORE INTO users
            (user_id, username, balance)
            VALUES (?, ?, 0)
        """, (user.id, user.username or "No username"))


def balance(user_id):
    with connect() as con:
        row = con.execute(
            "SELECT balance FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()
    return row[0] if row else 0


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register(update.effective_user)
    context.user_data.clear()

    if update.effective_user.id == ADMIN_ID:
        await update.message.reply_text(
            "👑 WINTER GOLD ADMIN PANEL\n"
            "Bot boshqaruv paneliga xush kelibsiz!\n\n"
            "/orders - Buyurtmalar\n"
            "/users - Mijozlar",
            reply_markup=MENU
        )
    else:
        await update.message.reply_text(
            "❄️ WINTER GOLD ga xush kelibsiz!\n\n"
            "🪙 100 Gold = 11 000 so‘m\n"
            "💳 Minimal to‘lov = 11 000 so‘m",
            reply_markup=MENU
        )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Bekor qilindi.",
        reply_markup=MENU
    )


async def admin_only(update, context):
    return update.effective_user.id == ADMIN_ID


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register(user)
    text = update.message.text

    if context.user_data.get("step") == "deposit":
        try:
            amount = int(text.replace(" ", ""))
            if amount < MIN_DEPOSIT:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                "❌ Eng kam to‘lov 11 000 so‘m.\n"
                "To‘g‘ri summani kiriting:"
            )
            return

        with connect() as con:
            cur = con.execute(
                "INSERT INTO payments (user_id, amount) VALUES (?, ?)",
                (user.id, amount)
            )
            payment_id = cur.lastrowid

        context.user_data["payment_id"] = payment_id
        context.user_data["step"] = "receipt"

        await update.message.reply_text(
            f"💳 To‘lov ma’lumotlari:\n\n"
            f"👤 Karta egasi: {CARD_NAME}\n"
            f"💳 Karta: {PAYMENT_CARD}\n"
            f"💰 Summa: {amount:,} so‘m\n\n"
            "To‘lovni amalga oshiring va chek rasmini yuboring."
        )
        return

    if context.user_data.get("step") == "gold":
        try:
            gold = int(text)
            if gold < 1 or gold > 100000:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                "❌ Gold miqdorini butun son bilan kiriting:"
            )
            return

        cost = gold * GOLD_PRICE

        if balance(user.id) < cost:
            await update.message.reply_text(
                f"❌ Balansingiz yetarli emas.\n"
                f"Kerak: {cost:,} so‘m\n"
                f"Balans: {balance(user.id):,} so‘m\n\n"
                "Avval balansingizni to‘ldiring."
            )
            context.user_data.clear()
            return

        with connect() as con:
            con.execute(
                "UPDATE users SET balance=balance-? WHERE user_id=?",
                (cost, user.id)
            )
            cur = con.execute(
                "INSERT INTO orders (user_id, gold, cost) "
                "VALUES (?, ?, ?)",
                (user.id, gold, cost)
            )
            order_id = cur.lastrowid

        context.user_data.clear()

        await update.message.reply_text(
            f"✅ Buyurtmangiz qabul qilindi!\n\n"
            f"📦 Buyurtma: #{order_id}\n"
            f"🪙 Gold: {gold}\n"
            f"💰 Narxi: {cost:,} so‘m\n\n"
            "Admin buyurtmangizni ko‘rib chiqadi.",
            reply_markup=MENU
        )

        buttons = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "✅ Bajarildi",
                callback_data=f"ord:done:{order_id}"
            ),
            InlineKeyboardButton(
                "↩️ Pulni qaytarish",
                callback_data=f"ord:refund:{order_id}"
            )
        ]])

        await context.bot.send_message(
            ADMIN_ID,
            f"📦 YANGI BUYURTMA #{order_id}\n\n"
            f"👤 Mijoz: {user.full_name}\n"
            f"🆔 ID: {user.id}\n"
            f"🪙 Gold: {gold}\n"
            f"💰 Narxi: {cost:,} so‘m",
            reply_markup=buttons
        )
        return

    if text == "💳 Balans to‘ldirish":
        context.user_data["step"] = "deposit"
        await update.message.reply_text(
            "💰 Qancha pul to‘ldirmoqchisiz?\n"
            "Minimal summa: 11 000 so‘m"
        )

    elif text == "🪙 Gold sotib olish":
        context.user_data["step"] = "gold"
        await update.message.reply_text(
            "🪙 Qancha Gold olmoqchisiz?\n"
            "1 Gold = 110 so‘m\n\n"
            "Gold miqdorini kiriting:"
        )

    elif text == "💰 Mening balansim":
        await update.message.reply_text(
            f"💰 Balansingiz: {balance(user.id):,} so‘m"
        )

    elif text == "📦 Mening buyurtmalarim":
        with connect() as con:
            rows = con.execute(
                "SELECT id, gold, cost, status FROM orders "
                "WHERE user_id=? ORDER BY id DESC LIMIT 10",
                (user.id,)
            ).fetchall()

        if not rows:
            await update.message.reply_text("Sizda buyurtmalar yo‘q.")
        else:
            result = "📦 BUYURTMALAR:\n\n"
            for oid, gold, cost, status in rows:
                result += (
                    f"#{oid} | {gold} Gold | {cost:,} so‘m\n"
                    f"Holati: {status}\n\n"
                )
            await update.message.reply_text(result)

    elif text == "☎️ Yordam":
        await update.message.reply_text(
            f"☎️ Admin bilan bog‘lanish: {HELP}"
        )

    else:
        await update.message.reply_text(
            "Kerakli bo‘limni tanlang.",
            reply_markup=MENU
        )


async def receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if context.user_data.get("step") != "receipt":
        return

    payment_id = context.user_data.get("payment_id")
    if not payment_id:
        await update.message.reply_text("To‘lov so‘rovi topilmadi.")
        return

    with connect() as con:
        row = con.execute(
            "SELECT amount, status FROM payments "
            "WHERE id=? AND user_id=?",
            (payment_id, user.id)
        ).fetchone()

        if not row or row[1] != "pending":
            await update.message.reply_text("To‘lov so‘rovi yaroqsiz.")
            context.user_data.clear()
            return

        con.execute(
            "UPDATE payments SET status='submitted' WHERE id=?",
            (payment_id,)
        )

    context.user_data.clear()

    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ Tasdiqlash",
            callback_data=f"pay:approve:{payment_id}"
        ),
        InlineKeyboardButton(
            "❌ Rad etish",
            callback_data=f"pay:reject:{payment_id}"
        )
    ]])

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=(
            f"🧾 YANGI TO‘LOV CHEKI\n\n"
            f"🆔 To‘lov: #{payment_id}\n"
            f"👤 Mijoz: {user.full_name}\n"
            f"ID: {user.id}\n"
            f"💰 Summa: {row[0]:,} so‘m"
        ),
        reply_markup=buttons
    )

    await update.message.reply_text(
        "✅ Chek adminga yuborildi.\n"
        "To‘lov tekshirilgach balansingiz to‘ldiriladi.",
        reply_markup=MENU
    )


async def admin_callback(update, context):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Siz admin emassiz!", show_alert=True)
        return

    await query.answer()
    parts = query.data.split(":")
    kind, action, item_id = parts
    item_id = int(item_id)

    if kind == "pay":
        with connect() as con:
            row = con.execute(
                "SELECT user_id, amount, status FROM payments WHERE id=?",
                (item_id,)
            ).fetchone()

            if not row or row[2] != "submitted":
                await query.message.reply_text(
                    "Bu to‘lov avval ko‘rib chiqilgan."
                )
                return

            uid, amount, status = row

            if action == "approve":
                con.execute(
                    "UPDATE payments SET status='approved' WHERE id=?",
                    (item_id,)
                )
                con.execute(
                    "UPDATE users SET balance=balance+? WHERE user_id=?",
                    (amount, uid)
                )
            elif action == "reject":
                con.execute(
                    "UPDATE payments SET status='rejected' WHERE id=?",
                    (item_id,)
                )
            else:
                return

        if action == "approve":
            await context.bot.send_message(
                uid,
                f"✅ To‘lov tasdiqlandi!\n"
                f"💰 Balansingizga {amount:,} so‘m qo‘shildi."
            )
            await query.edit_message_caption(
                caption=f"✅ To‘lov #{item_id} tasdiqlandi."
            )
        else:
            await context.bot.send_message(
                uid,
                "❌ To‘lov chekingiz rad etildi. "
                "Admin bilan bog‘laning."
            )
            await query.edit_message_caption(
                caption=f"❌ To‘lov #{item_id} rad etildi."
            )

    elif kind == "ord":
        with connect() as con:
            row = con.execute(
                "SELECT user_id, cost, status FROM orders WHERE id=?",
                (item_id,)
            ).fetchone()

            if not row or row[2] != "pending":
                await query.message.reply_text(
                    "Buyurtma avval ko‘rib chiqilgan."
                )
                return

            uid, cost, status = row

            if action == "done":
                con.execute(
                    "UPDATE orders SET status='done' WHERE id=?",
                    (item_id,)
                )
                message = "✅ Buyurtmangiz bajarildi!"
            elif action == "refund":
                con.execute(
                    "UPDATE orders SET status='refunded' WHERE id=?",
                    (item_id,)
                )
                con.execute(
                    "UPDATE users SET balance=balance+? WHERE user_id=?",
                    (cost, uid)
                )
                message = (
                    f"↩️ Buyurtma bekor qilindi. "
                    f"{cost:,} so‘m balansingizga qaytarildi."
                )
            else:
                return

        await context.bot.send_message(uid, message)
        await query.edit_message_text(
            f"📦 Buyurtma #{item_id} holati: {action}"
        )


async def orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update, context):
        return

    with connect() as con:
        rows = con.execute(
            "SELECT id, user_id, gold, cost, status "
            "FROM orders ORDER BY id DESC LIMIT 20"
        ).fetchall()

    if not rows:
        await update.message.reply_text("Buyurtmalar yo‘q.")
        return

    result = "📦 OXIRGI BUYURTMALAR:\n\n"
    for oid, uid, gold, cost, status in rows:
        result += (
            f"#{oid} | ID: {uid}\n"
            f"{gold} Gold | {cost:,} so‘m | {status}\n\n"
        )
    await update.message.reply_text(result)


async def users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update, context):
        return

    with connect() as con:
        rows = con.execute(
            "SELECT user_id, username, balance FROM users "
            "ORDER BY user_id DESC LIMIT 50"
        ).fetchall()

    if not rows:
        await update.message.reply_text("Mijozlar yo‘q.")
        return

    result = "👥 MIJOZLAR:\n\n"
    for uid, username, bal in rows:
        result += (
            f"@{username} | ID: {uid}\n"
            f"Balans: {bal:,} so‘m\n\n"
        )
    await update.message.reply_text(result)


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN secret topilmadi!")

    if not PAYMENT_CARD or not CARD_NAME:
        raise RuntimeError("Karta sozlamalari topilmadi!")

    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("orders", orders))
    app.add_handler(CommandHandler("users", users))

    app.add_handler(CallbackQueryHandler(admin_callback))
    app.add_handler(
        MessageHandler(filters.PHOTO, receipt)
    )
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
    )

    print("WINTER GOLD BOT ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()
