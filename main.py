
import os
import sqlite3
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# MAXFIY SOZLAMALAR
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8510722085
CARD = os.getenv("PAYMENT_CARD", "")
CARD_NAME = os.getenv("CARD_NAME", "Surayyo Shomrodova")
HELP = "@RayzeR5"

GOLD_PRICE = 110
MIN_TOPUP = 11000
SKIN_RATE = 1.2571

db = sqlite3.connect("winter_gold.db", check_same_thread=False)
db.execute("""CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0
)""")
db.execute("""CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid INTEGER, amount INTEGER, status TEXT DEFAULT 'pending'
)""")
db.execute("""CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid INTEGER, gold INTEGER, cost INTEGER,
    skin REAL, gameid TEXT, status TEXT DEFAULT 'new'
)""")
db.commit()

MENU = ReplyKeyboardMarkup([
    ["🪙 Gold sotib olish", "💰 Balans"],
    ["💳 Balans to‘ldirish", "🆔 Profil"],
    ["📋 Buyurtmalarim", "🆘 Yordam"]
], resize_keyboard=True)

def get_balance(uid):
    db.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (uid,))
    db.commit()
    return db.execute(
        "SELECT balance FROM users WHERE id=?", (uid,)
    ).fetchone()[0]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    get_balance(uid)
    context.user_data.clear()
    await update.message.reply_text(
        "🎄 Xush kelibsiz!\n"
        "❄️ WINTER GOLD ❄️\n\n"
        "🪙 100 Gold = 11 000 so‘m\n"
        "Minimal to‘lov: 11 000 so‘m",
        reply_markup=MENU
    )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    msg = update.message.text
    bal = get_balance(uid)

    if msg == "💰 Balans":
        await update.message.reply_text(f"💰 Balansingiz: {bal:,} so‘m")

    elif msg == "🆔 Profil":
        await update.message.reply_text(
            f"🆔 ID: {uid}\n💰 Balans: {bal:,} so‘m"
        )

    elif msg == "🆘 Yordam":
        await update.message.reply_text(f"Yordam: {HELP}")

    elif msg == "💳 Balans to‘ldirish":
        if not CARD:
            await update.message.reply_text(
                "To‘lov kartasi hali sozlanmagan. Adminga murojaat qiling."
            )
            return
        context.user_data.clear()
        context.user_data["step"] = "topup"
        await update.message.reply_text(
            f"💳 Karta: {CARD}\n"
            f"👤 Karta egasi: {CARD_NAME}\n\n"
            f"Minimal to‘lov: {MIN_TOPUP:,} so‘m.\n"
            "Qancha pul kiritmoqchisiz? Summani yuboring."
        )

    elif msg == "🪙 Gold sotib olish":
        context.user_data.clear()
        context.user_data["step"] = "gold"
        await update.message.reply_text(
            "Necha Gold olmoqchisiz? Miqdorni raqam bilan yuboring."
        )

    elif msg == "📋 Buyurtmalarim":
        rows = db.execute(
            "SELECT id,gold,skin,status FROM orders "
            "WHERE uid=? ORDER BY id DESC LIMIT 15", (uid,)
        ).fetchall()
        if not rows:
            await update.message.reply_text("Hozircha buyurtma yo‘q.")
        else:
            text = "\n".join(
                f"#{r[0]} | {r[1]} Gold | Skin: {r[2]:.2f} | {r[3]}"
                for r in rows
            )
            await update.message.reply_text(text)

    elif msg == "👑 Admin panel" and uid == ADMIN_ID:
        await update.message.reply_text(
            "/pending - kutilayotgan to‘lovlar\n"
            "/orders - oxirgi buyurtmalar\n"
            "/users - foydalanuvchilar soni"
        )

    elif context.user_data.get("step") == "topup":
        try:
            amount = int(msg.replace(" ", ""))
            if amount < MIN_TOPUP:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                f"Kamida {MIN_TOPUP:,} so‘m kiriting."
            )
            return

        cur = db.execute(
            "INSERT INTO payments(uid,amount) VALUES(?,?)",
            (uid, amount)
        )
        db.commit()
        pid = cur.lastrowid
        context.user_data.clear()
        context.user_data["payment_id"] = pid
        await update.message.reply_text(
            f"💳 Karta: {CARD}\n"
            f"👤 {CARD_NAME}\n"
            f"💰 To‘lov: {amount:,} so‘m\n\n"
            "To‘lovni amalga oshiring va chek rasmini shu chatga yuboring."
        )

    elif context.user_data.get("step") == "gold":
        try:
            gold = int(msg)
            if gold <= 0 or gold > 100000:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Gold miqdorini to‘g‘ri kiriting.")
            return

        cost = gold * GOLD_PRICE
        skin = gold * SKIN_RATE

        if bal < cost:
            await update.message.reply_text(
                f"Balansingiz yetarli emas.\n"
                f"Kerak: {cost:,} so‘m\n"
                f"Balans: {bal:,} so‘m"
            )
            return

        context.user_data["gold"] = gold
        context.user_data["cost"] = cost
        context.user_data["skin"] = skin
        context.user_data["step"] = "gameid"
        await update.message.reply_text(
            f"🪙 Gold: {gold}\n"
            f"💰 Narxi: {cost:,} so‘m\n"
            f"🎯 Skin joylash narxi: {skin:.2f} Gold\n\n"
            "Standoff 2 o‘yin ID raqamingizni yuboring."
        )

    elif context.user_data.get("step") == "gameid":
        gold = context.user_data["gold"]
        cost = context.user_data["cost"]
        skin = context.user_data["skin"]

        if not msg.strip():
            await update.message.reply_text("O‘yin ID raqamini yuboring.")
            return

        if get_balance(uid) < cost:
            context.user_data.clear()
            await update.message.reply_text("Balansingiz yetarli emas.")
            return

        db.execute(
            "UPDATE users SET balance=balance-? WHERE id=?", (cost, uid)
        )
        cur = db.execute(
            "INSERT INTO orders(uid,gold,cost,skin,gameid) VALUES(?,?,?,?,?)",
            (uid, gold, cost, skin, msg.strip())
        )
        db.commit()
        oid = cur.lastrowid
        context.user_data.clear()

        await update.message.reply_text(
            f"✅ Buyurtma #{oid} qabul qilindi!\n"
            f"🪙 Gold: {gold}\n"
            f"🎯 Skin narxi: {skin:.2f} Gold\n"
            "Admin buyurtmani tekshiradi."
        )
        await context.bot.send_message(
            ADMIN_ID,
            f"🛒 Yangi buyurtma #{oid}\n"
            f"Foydalanuvchi: {uid}\n"
            f"Gold: {gold}\nSkin: {skin:.2f}\n"
            f"O‘yin ID: {msg}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Bajarildi", callback_data=f"done:{oid}"),
                InlineKeyboardButton("↩️ Qaytarish", callback_data=f"refund:{oid}")
            ]])
        )

    else:
        await update.message.reply_text("Menyudan kerakli bo‘limni tanlang.")

async def receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pid = context.user_data.get("payment_id")
    if not pid:
        await update.message.reply_text("Avval balans to‘ldirish bo‘limidan boshlang.")
        return

    row = db.execute(
        "SELECT uid,amount,status FROM payments WHERE id=?", (pid,)
    ).fetchone()
    if not row or row[2] != "pending":
        await update.message.reply_text("Bu to‘lov so‘rovi topilmadi.")
        return

    await context.bot.send_photo(
        ADMIN_ID,
        update.message.photo[-1].file_id,
        caption=f"💳 To‘lov #{pid}\nID: {row[0]}\nSumma: {row[1]:,} so‘m",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"pay:{pid}")
        ]])
    )
    context.user_data.pop("payment_id", None)
    await update.message.reply_text("Chek adminga yuborildi. Tekshiruv kutilmoqda.")

async def admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if q.from_user.id != ADMIN_ID:
        return

    action, sid = q.data.split(":")
    sid = int(sid)

    if action == "pay":
        row = db.execute(
            "SELECT uid,amount,status FROM payments WHERE id=?", (sid,)
        ).fetchone()
        if not row or row[2] != "pending":
            await q.answer("Bu to‘lov avval ko‘rib chiqilgan.", show_alert=True)
            return

        db.execute("UPDATE users SET balance=balance+? WHERE id=?",
                   (row[1], row[0]))
        db.execute("UPDATE payments SET status='approved' WHERE id=?", (sid,))
        db.commit()
        await context.bot.send_message(
            row[0], f"✅ To‘lov tasdiqlandi!\nBalansingizga {row[1]:,} so‘m qo‘shildi."
        )
        await q.edit_message_caption("✅ To‘lov tasdiqlandi.")

    elif action in ("done", "refund"):
        row = db.execute(
            "SELECT uid,gold,cost,status FROM orders WHERE id=?", (sid,)
        ).fetchone()
        if not row or row[3] != "new":
            await q.answer("Buyurtma avval ko‘rib chiqilgan.", show_alert=True)
            return

        if action == "done":
            db.execute("UPDATE orders SET status='Bajarildi' WHERE id=?", (sid,))
            await context.bot.send_message(row[0], f"✅ #{sid} buyurtmangiz bajarildi.")
            await q.edit_message_text(f"✅ #{sid} bajarildi.")
        else:
            db.execute("UPDATE users SET balance=balance+? WHERE id=?",
                       (row[2], row[0]))
            db.execute("UPDATE orders SET status='Qaytarildi' WHERE id=?", (sid,))
            await context.bot.send_message(
                row[0], f"↩️ #{sid} bekor qilindi. {row[2]:,} so‘m balansga qaytarildi."
            )
            await q.edit_message_text(f"↩️ #{sid} bekor qilindi.")

        db.commit()

async def pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    rows = db.execute(
        "SELECT id,uid,amount FROM payments WHERE status='pending'"
    ).fetchall()
    text = "\n".join(
        f"#{r[0]} | ID {r[1]} | {r[2]:,} so‘m" for r in rows
    )
    await update.message.reply_text(text or "Kutilayotgan to‘lov yo‘q.")

async def admin_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    rows = db.execute(
        "SELECT id,uid,gold,status FROM orders ORDER BY id DESC LIMIT 20"
    ).fetchall()
    text = "\n".join(
        f"#{r[0]} | ID {r[1]} | {r[2]} Gold | {r[3]}" for r in rows
    )
    await update.message.reply_text(text or "Buyurtmalar yo‘q.")

async def admin_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    await update.message.reply_text(f"Foydalanuvchilar: {count}")

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN maxfiy sozlamasiga token kiriting.")

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pending", pending))
    app.add_handler(CommandHandler("orders", admin_orders))
    app.add_handler(CommandHandler("users", admin_users))
    app.add_handler(CallbackQueryHandler(admin_action))
    app.add_handler(MessageHandler(filters.PHOTO, receipt))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu))
    app.run_polling()

if __name__ == "__main__":
    main()

