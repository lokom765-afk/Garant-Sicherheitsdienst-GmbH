#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram-Bot für Sicherheitsdienst
===================================
Funktionen:
  - Mitarbeiter: Lohnabrechnung anfragen, Urlaubsantrag, Fragen stellen
  - Admin: alle Anfragen per Telegram erhalten & direkt antworten
  - Kanal: Dienstplan und Infos veröffentlichen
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

# ─── KONFIGURATION ──────────────────────────────────────────────────────────
# Werte werden aus Umgebungsvariablen gelesen (Railway) ODER direkt eingetragen
BOT_TOKEN     = os.environ.get("BOT_TOKEN", "DEIN_BOT_TOKEN_HIER")
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "123456789"))
KANAL_ID      = os.environ.get("KANAL_ID", "@dein_kanal")
# ────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Conversation States
(
    REGISTRIERUNG_NAME,
    REGISTRIERUNG_POSITION,
    LOHN_MONAT,
    LOHN_BESTAETIGUNG,
    URLAUB_VON,
    URLAUB_BIS,
    URLAUB_GRUND,
    URLAUB_BESTAETIGUNG,
    FRAGE_TEXT,
    ADMIN_ANTWORT,
) = range(10)

# ─── DATENBANK ──────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS mitarbeiter (
            user_id     INTEGER PRIMARY KEY,
            name        TEXT NOT NULL,
            position    TEXT NOT NULL,
            username    TEXT,
            registriert TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS anfragen (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            name        TEXT NOT NULL,
            typ         TEXT NOT NULL,
            details     TEXT NOT NULL,
            status      TEXT DEFAULT 'offen',
            erstellt    TEXT NOT NULL,
            antwort     TEXT
        )
    """)
    conn.commit()
    conn.close()

def get_mitarbeiter(user_id: int):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT * FROM mitarbeiter WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def save_mitarbeiter(user_id: int, name: str, position: str, username: str):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO mitarbeiter (user_id, name, position, username, registriert)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, name, position, username or "", datetime.now().strftime("%d.%m.%Y %H:%M")))
    conn.commit()
    conn.close()

def save_anfrage(user_id: int, name: str, typ: str, details: str) -> int:
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("""
        INSERT INTO anfragen (user_id, name, typ, details, erstellt)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, name, typ, details, datetime.now().strftime("%d.%m.%Y %H:%M")))
    anfrage_id = c.lastrowid
    conn.commit()
    conn.close()
    return anfrage_id

def update_anfrage_status(anfrage_id: int, status: str, antwort: str = None):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute(
        "UPDATE anfragen SET status = ?, antwort = ? WHERE id = ?",
        (status, antwort, anfrage_id)
    )
    conn.commit()
    conn.close()

def get_anfrage(anfrage_id: int):
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT * FROM anfragen WHERE id = ?", (anfrage_id,))
    row = c.fetchone()
    conn.close()
    return row

# ─── TASTATUR-LAYOUTS ────────────────────────────────────────────────────────

def haupt_menu():
    keyboard = [
        ["📄 Lohnabrechnung anfragen"],
        ["🏖️ Urlaubsantrag stellen"],
        ["❓ Frage an die Verwaltung"],
        ["📅 Dienstplan & Infos"],
        ["👤 Mein Profil"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def ja_nein_menu():
    keyboard = [["✅ Ja, absenden"], ["❌ Abbrechen"]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# ─── START & REGISTRIERUNG ────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    mitarbeiter = get_mitarbeiter(user_id)

    if mitarbeiter:
        await update.message.reply_text(
            f"👋 Willkommen zurück, *{mitarbeiter[1]}*!\n\n"
            "Was kann ich für Sie tun?",
            parse_mode="Markdown",
            reply_markup=haupt_menu()
        )
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            "👋 Willkommen beim *Sicherheitsdienst-Bot*!\n\n"
            "Für die erste Nutzung bitte kurz registrieren.\n\n"
            "📝 Wie lautet Ihr vollständiger Name?",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )
        return REGISTRIERUNG_NAME

async def registrierung_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["reg_name"] = update.message.text.strip()
    await update.message.reply_text(
        f"✅ Name: *{context.user_data['reg_name']}*\n\n"
        "💼 Was ist Ihre Position? (z.B. Wachmann, Schichtleiter, Objektschutz)",
        parse_mode="Markdown"
    )
    return REGISTRIERUNG_POSITION

async def registrierung_position(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = context.user_data["reg_name"]
    position = update.message.text.strip()
    user = update.effective_user
    save_mitarbeiter(user.id, name, position, user.username)

    # Admin benachrichtigen
    await context.bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=f"🆕 *Neuer Mitarbeiter registriert*\n\n"
             f"👤 Name: {name}\n"
             f"💼 Position: {position}\n"
             f"🔗 Telegram: @{user.username or 'kein Username'}\n"
             f"🕐 Zeit: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        parse_mode="Markdown"
    )

    await update.message.reply_text(
        f"✅ *Registrierung erfolgreich!*\n\n"
        f"👤 Name: {name}\n"
        f"💼 Position: {position}\n\n"
        "Sie können jetzt alle Funktionen nutzen. Was benötigen Sie?",
        parse_mode="Markdown",
        reply_markup=haupt_menu()
    )
    return ConversationHandler.END

# ─── HAUPTMENÜ HANDLER ────────────────────────────────────────────────────────

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    mitarbeiter = get_mitarbeiter(user_id)

    if not mitarbeiter:
        await update.message.reply_text(
            "⚠️ Bitte zuerst registrieren mit /start"
        )
        return

    if text == "📄 Lohnabrechnung anfragen":
        await update.message.reply_text(
            "📄 *Lohnabrechnung anfragen*\n\n"
            "Für welchen Monat benötigen Sie die Lohnabrechnung?\n"
            "_(Beispiel: März 2025)_",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )
        return LOHN_MONAT

    elif text == "🏖️ Urlaubsantrag stellen":
        await update.message.reply_text(
            "🏖️ *Urlaubsantrag*\n\n"
            "Ab wann möchten Sie Urlaub nehmen?\n"
            "_(Bitte Datum eingeben, z.B. 15.07.2025)_",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )
        return URLAUB_VON

    elif text == "❓ Frage an die Verwaltung":
        await update.message.reply_text(
            "❓ *Frage stellen*\n\n"
            "Schreiben Sie Ihre Frage – wir antworten so schnell wie möglich:",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )
        return FRAGE_TEXT

    elif text == "📅 Dienstplan & Infos":
        await update.message.reply_text(
            "📅 *Dienstplan & Informationen*\n\n"
            f"Alle aktuellen Informationen, Dienstpläne und Ankündigungen "
            f"finden Sie in unserem Kanal:\n\n"
            f"👉 {KANAL_ID}\n\n"
            "Bitte dem Kanal beitreten, um keine Neuigkeiten zu verpassen.",
            parse_mode="Markdown",
            reply_markup=haupt_menu()
        )

    elif text == "👤 Mein Profil":
        await update.message.reply_text(
            f"👤 *Ihr Profil*\n\n"
            f"📛 Name: {mitarbeiter[1]}\n"
            f"💼 Position: {mitarbeiter[2]}\n"
            f"📅 Registriert: {mitarbeiter[4]}\n\n"
            "Bei Änderungen bitte die Verwaltung kontaktieren.",
            parse_mode="Markdown",
            reply_markup=haupt_menu()
        )

# ─── LOHNABRECHNUNG ──────────────────────────────────────────────────────────

async def lohn_monat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["lohn_monat"] = update.message.text.strip()
    mitarbeiter = get_mitarbeiter(update.effective_user.id)
    await update.message.reply_text(
        f"📄 *Zusammenfassung Ihrer Anfrage:*\n\n"
        f"👤 Name: {mitarbeiter[1]}\n"
        f"📅 Monat: {context.user_data['lohn_monat']}\n\n"
        "Möchten Sie die Anfrage absenden?",
        parse_mode="Markdown",
        reply_markup=ja_nein_menu()
    )
    return LOHN_BESTAETIGUNG

async def lohn_bestaetigung(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "✅ Ja, absenden":
        user = update.effective_user
        mitarbeiter = get_mitarbeiter(user.id)
        monat = context.user_data["lohn_monat"]
        details = f"Monat: {monat}"
        anfrage_id = save_anfrage(user.id, mitarbeiter[1], "Lohnabrechnung", details)

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Erledigt", callback_data=f"erledigt_{anfrage_id}"),
            InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{anfrage_id}"),
        ]])

        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=f"📄 *Neue Lohnabrechnung-Anfrage #{anfrage_id}*\n\n"
                 f"👤 Mitarbeiter: {mitarbeiter[1]}\n"
                 f"💼 Position: {mitarbeiter[2]}\n"
                 f"📅 Monat: {monat}\n"
                 f"🕐 Zeit: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        await update.message.reply_text(
            "✅ *Anfrage gesendet!*\n\n"
            "Ihre Lohnabrechnung wird bearbeitet. Sie werden benachrichtigt.",
            parse_mode="Markdown",
            reply_markup=haupt_menu()
        )
    else:
        await update.message.reply_text(
            "❌ Anfrage abgebrochen.", reply_markup=haupt_menu()
        )
    return ConversationHandler.END

# ─── URLAUBSANTRAG ────────────────────────────────────────────────────────────

async def urlaub_von(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["urlaub_von"] = update.message.text.strip()
    await update.message.reply_text(
        "📅 Bis wann möchten Sie Urlaub nehmen?\n"
        "_(Bitte Datum eingeben, z.B. 22.07.2025)_",
        parse_mode="Markdown"
    )
    return URLAUB_BIS

async def urlaub_bis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["urlaub_bis"] = update.message.text.strip()
    await update.message.reply_text(
        "📝 Gibt es einen besonderen Grund oder eine Anmerkung?\n"
        "_(Optional – schreiben Sie 'Kein' wenn nichts)_",
        parse_mode="Markdown"
    )
    return URLAUB_GRUND

async def urlaub_grund(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["urlaub_grund"] = update.message.text.strip()
    mitarbeiter = get_mitarbeiter(update.effective_user.id)
    await update.message.reply_text(
        f"🏖️ *Zusammenfassung Urlaubsantrag:*\n\n"
        f"👤 Name: {mitarbeiter[1]}\n"
        f"📅 Von: {context.user_data['urlaub_von']}\n"
        f"📅 Bis: {context.user_data['urlaub_bis']}\n"
        f"📝 Anmerkung: {context.user_data['urlaub_grund']}\n\n"
        "Möchten Sie den Antrag absenden?",
        parse_mode="Markdown",
        reply_markup=ja_nein_menu()
    )
    return URLAUB_BESTAETIGUNG

async def urlaub_bestaetigung(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "✅ Ja, absenden":
        user = update.effective_user
        mitarbeiter = get_mitarbeiter(user.id)
        von = context.user_data["urlaub_von"]
        bis = context.user_data["urlaub_bis"]
        grund = context.user_data["urlaub_grund"]
        details = f"Von: {von} | Bis: {bis} | Anmerkung: {grund}"
        anfrage_id = save_anfrage(user.id, mitarbeiter[1], "Urlaubsantrag", details)

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Genehmigt", callback_data=f"genehmigt_{anfrage_id}"),
            InlineKeyboardButton("❌ Abgelehnt", callback_data=f"abgelehnt_{anfrage_id}"),
            InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{anfrage_id}"),
        ]])

        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=f"🏖️ *Neuer Urlaubsantrag #{anfrage_id}*\n\n"
                 f"👤 Mitarbeiter: {mitarbeiter[1]}\n"
                 f"💼 Position: {mitarbeiter[2]}\n"
                 f"📅 Von: {von}\n"
                 f"📅 Bis: {bis}\n"
                 f"📝 Anmerkung: {grund}\n"
                 f"🕐 Eingereicht: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        await update.message.reply_text(
            "✅ *Urlaubsantrag gesendet!*\n\n"
            "Ihr Antrag wird geprüft. Sie erhalten eine Rückmeldung.",
            parse_mode="Markdown",
            reply_markup=haupt_menu()
        )
    else:
        await update.message.reply_text(
            "❌ Antrag abgebrochen.", reply_markup=haupt_menu()
        )
    return ConversationHandler.END

# ─── FRAGE AN VERWALTUNG ─────────────────────────────────────────────────────

async def frage_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    mitarbeiter = get_mitarbeiter(user.id)
    frage = update.message.text.strip()
    anfrage_id = save_anfrage(user.id, mitarbeiter[1], "Frage", frage)

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("📩 Antworten", callback_data=f"antworten_{anfrage_id}"),
    ]])

    await context.bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=f"❓ *Neue Frage #{anfrage_id}*\n\n"
             f"👤 Mitarbeiter: {mitarbeiter[1]}\n"
             f"💼 Position: {mitarbeiter[2]}\n"
             f"❓ Frage: {frage}\n"
             f"🕐 Zeit: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await update.message.reply_text(
        "✅ *Ihre Frage wurde übermittelt!*\n\n"
        "Wir antworten so schnell wie möglich.",
        parse_mode="Markdown",
        reply_markup=haupt_menu()
    )
    return ConversationHandler.END

# ─── ADMIN: CALLBACK BUTTONS ──────────────────────────────────────────────────

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_CHAT_ID:
        await query.answer("❌ Keine Berechtigung.", show_alert=True)
        return

    data = query.data
    parts = data.split("_")
    aktion = parts[0]
    anfrage_id = int(parts[1])
    anfrage = get_anfrage(anfrage_id)

    if not anfrage:
        await query.edit_message_text("⚠️ Anfrage nicht gefunden.")
        return

    user_id = anfrage[1]

    if aktion == "erledigt":
        update_anfrage_status(anfrage_id, "erledigt")
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ *Ihre Anfrage wurde bearbeitet!*\n\n"
                 f"📄 Lohnabrechnung #{anfrage_id} wird in Kürze zugestellt.",
            parse_mode="Markdown"
        )
        await query.edit_message_text(
            query.message.text + "\n\n✅ *Status: Erledigt*",
            parse_mode="Markdown"
        )

    elif aktion == "genehmigt":
        update_anfrage_status(anfrage_id, "genehmigt")
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ *Urlaubsantrag genehmigt!*\n\n"
                 f"Ihr Antrag #{anfrage_id} wurde genehmigt. Guten Urlaub! 🏖️",
            parse_mode="Markdown"
        )
        await query.edit_message_text(
            query.message.text + "\n\n✅ *Status: Genehmigt*",
            parse_mode="Markdown"
        )

    elif aktion == "abgelehnt":
        update_anfrage_status(anfrage_id, "abgelehnt")
        await context.bot.send_message(
            chat_id=user_id,
            text=f"❌ *Urlaubsantrag leider abgelehnt.*\n\n"
                 f"Antrag #{anfrage_id} konnte nicht genehmigt werden. "
                 f"Bitte wenden Sie sich an die Verwaltung.",
            parse_mode="Markdown"
        )
        await query.edit_message_text(
            query.message.text + "\n\n❌ *Status: Abgelehnt*",
            parse_mode="Markdown"
        )

    elif aktion == "antworten":
        context.user_data["antwort_anfrage_id"] = anfrage_id
        context.user_data["antwort_user_id"] = user_id
        await query.message.reply_text(
            f"📩 Antwort auf Anfrage #{anfrage_id} ({anfrage[3]}):\n"
            "Bitte schreiben Sie Ihre Antwort:",
            reply_markup=ReplyKeyboardRemove()
        )
        return ADMIN_ANTWORT

async def admin_antwort_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID:
        return ConversationHandler.END

    antwort = update.message.text.strip()
    anfrage_id = context.user_data.get("antwort_anfrage_id")
    user_id = context.user_data.get("antwort_user_id")
    anfrage = get_anfrage(anfrage_id)

    update_anfrage_status(anfrage_id, "beantwortet", antwort)

    await context.bot.send_message(
        chat_id=user_id,
        text=f"📩 *Antwort der Verwaltung auf Anfrage #{anfrage_id}:*\n\n"
             f"_{antwort}_",
        parse_mode="Markdown"
    )
    await update.message.reply_text(
        f"✅ Antwort wurde an Mitarbeiter gesendet.",
        reply_markup=haupt_menu()
    )
    return ConversationHandler.END

# ─── ADMIN: BROADCAST & DIENSTPLAN ───────────────────────────────────────────

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-Befehl: /broadcast Nachricht an alle Mitarbeiter"""
    if update.effective_user.id != ADMIN_CHAT_ID:
        return
    if not context.args:
        await update.message.reply_text("Nutzung: /broadcast Ihre Nachricht hier")
        return

    nachricht = " ".join(context.args)
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT user_id, name FROM mitarbeiter")
    alle = c.fetchall()
    conn.close()

    gesendet = 0
    for user_id, name in alle:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"📢 *Mitteilung der Verwaltung:*\n\n{nachricht}",
                parse_mode="Markdown"
            )
            gesendet += 1
        except Exception:
            pass

    await update.message.reply_text(
        f"✅ Nachricht an {gesendet} Mitarbeiter gesendet."
    )

async def dienstplan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-Befehl: /dienstplan — Dienstplan im Kanal veröffentlichen"""
    if update.effective_user.id != ADMIN_CHAT_ID:
        return
    if not context.args:
        await update.message.reply_text(
            "Nutzung: /dienstplan Zeitraum | Details\n"
            "Beispiel: /dienstplan KW28 | Mo-Fr 06:00-14:00 Objekt A"
        )
        return

    inhalt = " ".join(context.args)
    try:
        await context.bot.send_message(
            chat_id=KANAL_ID,
            text=f"📅 *Dienstplan*\n\n{inhalt}\n\n"
                 f"_Veröffentlicht: {datetime.now().strftime('%d.%m.%Y %H:%M')}_",
            parse_mode="Markdown"
        )
        await update.message.reply_text("✅ Dienstplan im Kanal veröffentlicht.")
    except Exception as e:
        await update.message.reply_text(f"❌ Fehler: {e}")

async def alle_mitarbeiter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-Befehl: /mitarbeiter — Liste aller registrierten Mitarbeiter"""
    if update.effective_user.id != ADMIN_CHAT_ID:
        return
    conn = sqlite3.connect("bot_data.db")
    c = conn.cursor()
    c.execute("SELECT name, position, username, registriert FROM mitarbeiter")
    alle = c.fetchall()
    conn.close()

    if not alle:
        await update.message.reply_text("Noch keine Mitarbeiter registriert.")
        return

    text = f"👥 *Registrierte Mitarbeiter ({len(alle)}):*\n\n"
    for i, (name, pos, uname, datum) in enumerate(alle, 1):
        text += f"{i}. *{name}* — {pos}\n   @{uname or 'kein Username'} | {datum}\n\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_hilfe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-Befehl: /admin — alle Admin-Befehle anzeigen"""
    if update.effective_user.id != ADMIN_CHAT_ID:
        return
    await update.message.reply_text(
        "🛠️ *Admin-Befehle:*\n\n"
        "/mitarbeiter — alle registrierten Mitarbeiter\n"
        "/broadcast Nachricht — an alle Mitarbeiter senden\n"
        "/dienstplan KW | Details — Dienstplan im Kanal posten\n"
        "/admin — diese Hilfe anzeigen",
        parse_mode="Markdown"
    )

async def abbrechen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "❌ Abgebrochen.", reply_markup=haupt_menu()
    )
    return ConversationHandler.END

# ─── HAUPT ────────────────────────────────────────────────────────────────────

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    # Registrierung ConversationHandler
    reg_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            REGISTRIERUNG_NAME:     [MessageHandler(filters.TEXT & ~filters.COMMAND, registrierung_name)],
            REGISTRIERUNG_POSITION: [MessageHandler(filters.TEXT & ~filters.COMMAND, registrierung_position)],
        },
        fallbacks=[CommandHandler("abbrechen", abbrechen)],
    )

    # Mitarbeiter ConversationHandler
    mitarbeiter_handler = ConversationHandler(
        entry_points=[MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.Regex(
                "^(📄 Lohnabrechnung anfragen|🏖️ Urlaubsantrag stellen|❓ Frage an die Verwaltung)$"
            ),
            menu_handler
        )],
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

    # Admin Antwort ConversationHandler
    admin_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_callback, pattern="^antworten_")],
        states={
            ADMIN_ANTWORT: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.User(ADMIN_CHAT_ID),
                admin_antwort_text
            )],
        },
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

    logger.info("✅ Bot gestartet!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
