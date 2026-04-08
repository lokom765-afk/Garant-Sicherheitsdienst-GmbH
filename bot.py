#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram-Bot für Sicherheitsdienst — Garant GmbH
"""

import logging
import sqlite3
import os
from datetime import datetime
from telegram import (
    Update, ReplyKeyboardMarkup, ReplyKeyboardRemove,
    InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, ContextTypes, filters
)

BOT_TOKEN     = os.environ.get("BOT_TOKEN", "DEIN_BOT_TOKEN_HIER")
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "123456789"))
KANAL_ID      = os.environ.get("KANAL_ID", "@dein_kanal")
GRUPPE_ID     = int(os.environ.get("GRUPPE_ID", "0"))

# Alle Admins — Hauptadmin + bis zu 2 weitere
_admin2 = os.environ.get("ADMIN2_ID", "0")
_admin3 = os.environ.get("ADMIN3_ID", "0")
ALLE_ADMINS = [ADMIN_CHAT_ID]
if _admin2 != "0": ALLE_ADMINS.append(int(_admin2))
if _admin3 != "0": ALLE_ADMINS.append(int(_admin3))

async def notify_alle_admins(bot, text, reply_markup=None):
    """Sendet eine Nachricht an alle Admins."""
    for admin_id in ALLE_ADMINS:
        try:
            await bot.send_message(chat_id=admin_id, text=text, parse_mode="Markdown", reply_markup=reply_markup)
        except Exception as e:
            logger.warning(f"Admin {admin_id} nicht erreichbar: {e}")

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

(
    REG_NAME, REG_GEBDATUM, REG_QUALIFIKATION, REG_34A, REG_SACHKUNDE, REG_GSSK,
    LOHN_MONAT, LOHN_BESTAETIGUNG,
    URLAUB_VON, URLAUB_BIS, URLAUB_GRUND, URLAUB_BESTAETIGUNG,
    FRAGE_TEXT, ADMIN_ANTWORT,
) = range(14)

def init_db():
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS mitarbeiter (
        user_id INTEGER PRIMARY KEY, name TEXT NOT NULL,
        geburtsdatum TEXT, qualifikation TEXT, para34a TEXT,
        sachkunde TEXT, gssk TEXT, username TEXT, registriert TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS anfragen (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        name TEXT NOT NULL, typ TEXT NOT NULL, details TEXT NOT NULL,
        status TEXT DEFAULT 'offen', erstellt TEXT NOT NULL, antwort TEXT)""")
    conn.commit(); conn.close()

def get_mitarbeiter(user_id):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT * FROM mitarbeiter WHERE user_id = ?", (user_id,))
    row = c.fetchone(); conn.close(); return row

def save_mitarbeiter(user_id, name, geb, qual, p34, sk, gssk, username):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO mitarbeiter VALUES (?,?,?,?,?,?,?,?,?)",
              (user_id, name, geb, qual, p34, sk, gssk, username or "",
               datetime.now().strftime("%d.%m.%Y %H:%M")))
    conn.commit(); conn.close()

def save_anfrage(user_id, name, typ, details):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("INSERT INTO anfragen (user_id,name,typ,details,erstellt) VALUES (?,?,?,?,?)",
              (user_id, name, typ, details, datetime.now().strftime("%d.%m.%Y %H:%M")))
    aid = c.lastrowid; conn.commit(); conn.close(); return aid

def update_anfrage_status(aid, status, antwort=None):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("UPDATE anfragen SET status=?, antwort=? WHERE id=?", (status, antwort, aid))
    conn.commit(); conn.close()

def get_anfrage(aid):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT * FROM anfragen WHERE id=?", (aid,))
    row = c.fetchone(); conn.close(); return row

async def ist_gruppenmitglied(bot, user_id):
    if GRUPPE_ID == 0:
        return True
    try:
        member = await bot.get_chat_member(GRUPPE_ID, user_id)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

def haupt_menu():
    return ReplyKeyboardMarkup([
        ["📄 Lohnabrechnung anfragen"],
        ["🏖️ Urlaubsantrag stellen"],
        ["❓ Frage an die Verwaltung"],
        ["📅 Dienstplan & Infos"],
        ["👤 Mein Profil"],
    ], resize_keyboard=True)

def ja_nein_menu():
    return ReplyKeyboardMarkup([["✅ Ja, absenden"], ["❌ Abbrechen"]], resize_keyboard=True)

def ja_nein_vorhanden():
    return ReplyKeyboardMarkup([["✅ Ja, vorhanden"], ["❌ Nicht vorhanden"]], resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await ist_gruppenmitglied(context.bot, user_id):
        await update.message.reply_text(
            "⛔ Kein Zugang.\n\nSie müssen Mitglied der Garant-Gruppe sein.\nBitte wenden Sie sich an die Verwaltung.",
            reply_markup=ReplyKeyboardRemove())
        return ConversationHandler.END
    m = get_mitarbeiter(user_id)
    if m:
        await update.message.reply_text(f"👋 Willkommen zurück, *{m[1]}*!\n\nWas kann ich für Sie tun?",
            parse_mode="Markdown", reply_markup=haupt_menu())
        return ConversationHandler.END
    await update.message.reply_text(
        "👋 Willkommen beim *Garant Sicherheitsdienst Bot*!\n\nBitte kurz registrieren.\n\n📝 Vollständiger Name?",
        parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
    return REG_NAME

async def reg_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(
        f"✅ Name: *{context.user_data['name']}*\n\n🎂 Geburtsdatum? _(TT.MM.JJJJ)_",
        parse_mode="Markdown")
    return REG_GEBDATUM

async def reg_gebdatum(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["geb"] = update.message.text.strip()
    await update.message.reply_text(
        "💼 Qualifikation?\n_(z.B. Wachmann, Schichtleiter, Objektschutz, Türsteher)_",
        parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
    return REG_QUALIFIKATION

async def reg_qualifikation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["qual"] = update.message.text.strip()
    await update.message.reply_text("🪪 *§34a Sachkundeprüfung* vorhanden?",
        parse_mode="Markdown", reply_markup=ja_nein_vorhanden())
    return REG_34A

async def reg_34a(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["p34"] = "Ja ✅" if "Ja" in update.message.text else "Nein ❌"
    await update.message.reply_text("📋 *Sachkunde* vorhanden?",
        parse_mode="Markdown", reply_markup=ja_nein_vorhanden())
    return REG_SACHKUNDE

async def reg_sachkunde(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["sk"] = "Ja ✅" if "Ja" in update.message.text else "Nein ❌"
    await update.message.reply_text("🔫 *GSSK* vorhanden?",
        parse_mode="Markdown", reply_markup=ja_nein_vorhanden())
    return REG_GSSK

async def reg_gssk(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["gssk"] = "Ja ✅" if "Ja" in update.message.text else "Nein ❌"
    user = update.effective_user
    d = context.user_data
    save_mitarbeiter(user.id, d["name"], d["geb"], d["qual"], d["p34"], d["sk"], d["gssk"], user.username)
    await notify_alle_admins(context.bot,
        f"🆕 *Neuer Mitarbeiter*\n\n"
        f"👤 {d['name']} | 🎂 {d['geb']}\n"
        f"💼 {d['qual']}\n"
        f"🪪 §34a: {d['p34']} | Sachkunde: {d['sk']} | GSSK: {d['gssk']}\n"
        f"🔗 @{user.username or '—'} | 🕐 {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    await update.message.reply_text(
        f"✅ *Registrierung erfolgreich!*\n\n"
        f"👤 {d['name']} | 🎂 {d['geb']}\n"
        f"💼 {d['qual']}\n"
        f"🪪 §34a: {d['p34']} | Sachkunde: {d['sk']} | GSSK: {d['gssk']}\n\nWas benötigen Sie?",
        parse_mode="Markdown", reply_markup=haupt_menu())
    return ConversationHandler.END

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    if not await ist_gruppenmitglied(context.bot, user_id):
        await update.message.reply_text("⛔ Kein Zugang.", reply_markup=ReplyKeyboardRemove())
        return
    m = get_mitarbeiter(user_id)
    if not m:
        await update.message.reply_text("⚠️ Bitte zuerst /start eingeben.")
        return
    if text == "📄 Lohnabrechnung anfragen":
        await update.message.reply_text(
            "📄 *Lohnabrechnung anfragen*\n\nFür welchen Monat? _(z.B. März 2025)_",
            parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
        return LOHN_MONAT
    elif text == "🏖️ Urlaubsantrag stellen":
        await update.message.reply_text(
            "🏖️ *Urlaubsantrag*\n\nAb wann? _(z.B. 15.07.2025)_",
            parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
        return URLAUB_VON
    elif text == "❓ Frage an die Verwaltung":
        await update.message.reply_text("❓ Schreiben Sie Ihre Frage:",
            parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
        return FRAGE_TEXT
    elif text == "📅 Dienstplan & Infos":
        await update.message.reply_text(
            f"📅 *Dienstplan & Infos*\n\n👉 {KANAL_ID}",
            parse_mode="Markdown", reply_markup=haupt_menu())
    elif text == "👤 Mein Profil":
        await update.message.reply_text(
            f"👤 *Mein Profil*\n\n"
            f"📛 {m[1]} | 🎂 {m[2] or '—'}\n"
            f"💼 {m[3] or '—'}\n"
            f"🪪 §34a: {m[4] or '—'} | Sachkunde: {m[5] or '—'} | GSSK: {m[6] or '—'}\n"
            f"📅 Registriert: {m[8]}",
            parse_mode="Markdown", reply_markup=haupt_menu())

async def lohn_monat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["lohn_monat"] = update.message.text.strip()
    m = get_mitarbeiter(update.effective_user.id)
    await update.message.reply_text(
        f"📄 *Zusammenfassung:*\n👤 {m[1]}\n📅 Monat: {context.user_data['lohn_monat']}\n\nAbsenden?",
        parse_mode="Markdown", reply_markup=ja_nein_menu())
    return LOHN_BESTAETIGUNG

async def lohn_bestaetigung(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "✅ Ja, absenden":
        user = update.effective_user
        m = get_mitarbeiter(user.id)
        monat = context.user_data["lohn_monat"]
        aid = save_anfrage(user.id, m[1], "Lohnabrechnung", f"Monat: {monat}")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Erledigt", callback_data=f"erledigt_{aid}"),
            InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{aid}"),
        ]])
        await notify_alle_admins(context.bot,
            f"📄 *Lohnabrechnung #{aid}*\n\n👤 {m[1]} | 🎂 {m[2]}\n💼 {m[3]}\n📅 {monat}\n🕐 {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            kb)
        await update.message.reply_text("✅ *Anfrage gesendet!*", parse_mode="Markdown", reply_markup=haupt_menu())
    else:
        await update.message.reply_text("❌ Abgebrochen.", reply_markup=haupt_menu())
    return ConversationHandler.END

async def urlaub_von(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["uv"] = update.message.text.strip()
    await update.message.reply_text("📅 Bis wann? _(z.B. 22.07.2025)_", parse_mode="Markdown")
    return URLAUB_BIS

async def urlaub_bis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["ub"] = update.message.text.strip()
    await update.message.reply_text("📝 Anmerkung? _(Optional — 'Kein' wenn nichts)_", parse_mode="Markdown")
    return URLAUB_GRUND

async def urlaub_grund(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["ug"] = update.message.text.strip()
    m = get_mitarbeiter(update.effective_user.id)
    await update.message.reply_text(
        f"🏖️ *Urlaubsantrag:*\n👤 {m[1]}\n📅 Von: {context.user_data['uv']} | Bis: {context.user_data['ub']}\n📝 {context.user_data['ug']}\n\nAbsenden?",
        parse_mode="Markdown", reply_markup=ja_nein_menu())
    return URLAUB_BESTAETIGUNG

async def urlaub_bestaetigung(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "✅ Ja, absenden":
        user = update.effective_user
        m = get_mitarbeiter(user.id)
        von, bis, grund = context.user_data["uv"], context.user_data["ub"], context.user_data["ug"]
        aid = save_anfrage(user.id, m[1], "Urlaubsantrag", f"Von: {von} | Bis: {bis} | {grund}")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Genehmigt", callback_data=f"genehmigt_{aid}"),
            InlineKeyboardButton("❌ Abgelehnt", callback_data=f"abgelehnt_{aid}"),
            InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{aid}"),
        ]])
        await notify_alle_admins(context.bot,
            f"🏖️ *Urlaubsantrag #{aid}*\n\n👤 {m[1]} | 🎂 {m[2]}\n💼 {m[3]}\n📅 {von} → {bis}\n📝 {grund}\n🕐 {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            kb)
        await update.message.reply_text("✅ *Urlaubsantrag gesendet!*", parse_mode="Markdown", reply_markup=haupt_menu())
    else:
        await update.message.reply_text("❌ Abgebrochen.", reply_markup=haupt_menu())
    return ConversationHandler.END

async def frage_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    m = get_mitarbeiter(user.id)
    frage = update.message.text.strip()
    aid = save_anfrage(user.id, m[1], "Frage", frage)
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{aid}")]])
    await notify_alle_admins(context.bot,
        f"❓ *Frage #{aid}*\n\n👤 {m[1]} | 💼 {m[3]}\n❓ {frage}\n🕐 {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        kb)
    await update.message.reply_text("✅ *Frage gesendet!*", parse_mode="Markdown", reply_markup=haupt_menu())
    return ConversationHandler.END

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_CHAT_ID:
        await query.answer("❌ Keine Berechtigung.", show_alert=True); return
    parts = query.data.split("_")
    aktion, aid = parts[0], int(parts[1])
    anfrage = get_anfrage(aid)
    if not anfrage:
        await query.edit_message_text("⚠️ Nicht gefunden."); return
    uid = anfrage[1]
    if aktion == "erledigt":
        update_anfrage_status(aid, "erledigt")
        await context.bot.send_message(chat_id=uid, text=f"✅ *Ihre Lohnabrechnung #{aid} wird zugestellt.*", parse_mode="Markdown")
        await query.edit_message_text(query.message.text + "\n\n✅ *Erledigt*", parse_mode="Markdown")
    elif aktion == "genehmigt":
        update_anfrage_status(aid, "genehmigt")
        await context.bot.send_message(chat_id=uid, text=f"✅ *Urlaubsantrag #{aid} genehmigt!* 🏖️", parse_mode="Markdown")
        await query.edit_message_text(query.message.text + "\n\n✅ *Genehmigt*", parse_mode="Markdown")
    elif aktion == "abgelehnt":
        update_anfrage_status(aid, "abgelehnt")
        await context.bot.send_message(chat_id=uid, text=f"❌ *Urlaubsantrag #{aid} abgelehnt.*\nBitte Verwaltung kontaktieren.", parse_mode="Markdown")
        await query.edit_message_text(query.message.text + "\n\n❌ *Abgelehnt*", parse_mode="Markdown")
    elif aktion == "antworten":
        context.user_data["antwort_aid"] = aid
        context.user_data["antwort_uid"] = uid
        await query.message.reply_text(f"📩 Antwort auf #{aid}:\nSchreiben Sie Ihre Antwort:", reply_markup=ReplyKeyboardRemove())
        return ADMIN_ANTWORT

async def admin_antwort_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return ConversationHandler.END
    antwort = update.message.text.strip()
    aid = context.user_data.get("antwort_aid")
    uid = context.user_data.get("antwort_uid")
    update_anfrage_status(aid, "beantwortet", antwort)
    await context.bot.send_message(chat_id=uid, text=f"📩 *Antwort der Verwaltung:*\n\n_{antwort}_", parse_mode="Markdown")
    await update.message.reply_text("✅ Antwort gesendet.", reply_markup=haupt_menu())
    return ConversationHandler.END

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return
    if not context.args:
        await update.message.reply_text("Nutzung: /broadcast Nachricht"); return
    nachricht = " ".join(context.args)
    conn = sqlite3.connect("bot_data.db"); c = conn.cursor()
    c.execute("SELECT user_id FROM mitarbeiter"); alle = c.fetchall(); conn.close()
    gesendet = 0
    for (uid,) in alle:
        try:
            await context.bot.send_message(chat_id=uid, text=f"📢 *Verwaltung:*\n\n{nachricht}", parse_mode="Markdown")
            gesendet += 1
        except: pass
    await update.message.reply_text(f"✅ An {gesendet} Mitarbeiter gesendet.")

async def dienstplan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return
    if not context.args:
        await update.message.reply_text("Nutzung: /dienstplan KW28 | Details"); return
    try:
        await context.bot.send_message(chat_id=KANAL_ID,
            text=f"📅 *Dienstplan*\n\n{' '.join(context.args)}\n\n_{datetime.now().strftime('%d.%m.%Y %H:%M')}_",
            parse_mode="Markdown")
        await update.message.reply_text("✅ Dienstplan veröffentlicht.")
    except Exception as e:
        await update.message.reply_text(f"❌ Fehler: {e}")

async def alle_mitarbeiter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return
    conn = sqlite3.connect("bot_data.db"); c = conn.cursor()
    c.execute("SELECT name,geburtsdatum,qualifikation,para34a,sachkunde,gssk,username,registriert FROM mitarbeiter")
    alle = c.fetchall(); conn.close()
    if not alle:
        await update.message.reply_text("Noch keine Mitarbeiter."); return
    text = f"👥 *Mitarbeiter ({len(alle)}):*\n\n"
    for i, (name, geb, qual, p34, sk, gssk, uname, datum) in enumerate(alle, 1):
        text += f"{i}. *{name}* | 🎂 {geb}\n   💼 {qual}\n   §34a: {p34} | SK: {sk} | GSSK: {gssk}\n   @{uname or '—'} | {datum}\n\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def gruppe_id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return
    chat = update.effective_chat
    await update.message.reply_text(f"Chat ID: `{chat.id}`\nTyp: {chat.type}\nName: {chat.title or '—'}", parse_mode="Markdown")

async def admin_hilfe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID: return
    await update.message.reply_text(
        "🛠️ *Admin-Befehle:*\n\n"
        "/mitarbeiter — alle Mitarbeiter\n"
        "/broadcast Nachricht — an alle senden\n"
        "/dienstplan KW | Details — im Kanal posten\n"
        "/gruppeid — Gruppen-ID anzeigen\n"
        "/admin — diese Hilfe", parse_mode="Markdown")

async def abbrechen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Abgebrochen.", reply_markup=haupt_menu())
    return ConversationHandler.END

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    reg_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            REG_NAME:          [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_name)],
            REG_GEBDATUM:      [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_gebdatum)],
            REG_QUALIFIKATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_qualifikation)],
            REG_34A:           [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_34a)],
            REG_SACHKUNDE:     [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_sachkunde)],
            REG_GSSK:          [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_gssk)],
        },
        fallbacks=[CommandHandler("abbrechen", abbrechen)],
    )

    mitarbeiter_handler = ConversationHandler(
        entry_points=[MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.Regex(
                "^(📄 Lohnabrechnung anfragen|🏖️ Urlaubsantrag stellen|❓ Frage an die Verwaltung)$"),
            menu_handler)],
        states={
            LOHN_MONAT:          [MessageHandler(filters.TEXT & ~filters.COMMAND, lohn_monat)],
            LOHN_BESTAETIGUNG:   [MessageHandler(filters.TEXT & ~filters.COMMAND, lohn_bestaetigung)],
            URLAUB_VON:          [MessageHandler(filters.TEXT & ~filters.COMMAND, urlaub_von)],
            URLAUB_BIS:          [MessageHandler(filters.TEXT & ~filters.COMMAND, urlaub_bis)],
            URLAUB_GRUND:        [MessageHandler(filters.TEXT & ~filters.COMMAND, urlaub_grund)],
            URLAUB_BESTAETIGUNG: [MessageHandler(filters.TEXT & ~filters.COMMAND, urlaub_bestaetigung)],
            FRAGE_TEXT:          [MessageHandler(filters.TEXT & ~filters.COMMAND, frage_text)],
        },
        fallbacks=[CommandHandler("abbrechen", abbrechen)],
    )

    admin_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_callback, pattern="^antworten_")],
        states={ADMIN_ANTWORT: [MessageHandler(filters.TEXT & ~filters.COMMAND & filters.User(ADMIN_CHAT_ID), admin_antwort_text)]},
        fallbacks=[],
    )

    app.add_handler(reg_handler)
    app.add_handler(mitarbeiter_handler)
    app.add_handler(admin_handler)
    app.add_handler(CallbackQueryHandler(admin_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu_handler))
    app.add_handler(CommandHandler("admin", admin_hilfe))
    app.add_handler(CommandHandler("mitarbeiter", alle_mitarbeiter))
    app.add_handler(CommandHandler("broadcast", broadcast))
    app.add_handler(CommandHandler("dienstplan", dienstplan))
    app.add_handler(CommandHandler("gruppeid", gruppe_id_cmd))

    logger.info("✅ Bot gestartet!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
