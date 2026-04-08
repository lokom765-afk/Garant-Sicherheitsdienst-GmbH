# 📋 ANLEITUNG: Telegram-Bot einrichten
## Инструкция по запуску бота

---

## SCHRITT 1: Bot bei Telegram erstellen (5 Minuten)

1. Öffnen Sie Telegram und suchen Sie nach **@BotFather**
2. Senden Sie: `/newbot`
3. Geben Sie einen Namen ein (z.B. `Sicherheitsdienst Müller`)
4. Geben Sie einen Username ein (muss auf `bot` enden, z.B. `sicherheit_mueller_bot`)
5. BotFather gibt Ihnen einen **Token** (sieht so aus: `7123456789:AAF...`)
6. Diesen Token brauchen Sie gleich!

---

## SCHRITT 2: Ihre Telegram-ID herausfinden

1. Suchen Sie in Telegram nach **@userinfobot**
2. Senden Sie `/start`
3. Ihr Bot sendet Ihnen Ihre **ID** (eine Zahl, z.B. `123456789`)
4. Diese ID ist Ihr `ADMIN_CHAT_ID`

---

## SCHRITT 3: Kanal erstellen (für Dienstplan)

1. In Telegram: Neuer Kanal erstellen
2. Einen öffentlichen Link vergeben (z.B. `@sicherheit_dienstplan`)
3. Ihren Bot als **Admin** in den Kanal hinzufügen
4. Diesen Link brauchen Sie als `KANAL_ID`

---

## SCHRITT 4: bot.py konfigurieren

Öffnen Sie `bot.py` und ändern Sie diese 3 Zeilen oben:

```python
BOT_TOKEN = "HIER_IHREN_TOKEN_EINFÜGEN"     # Von BotFather
ADMIN_CHAT_ID = 123456789                    # Ihre Telegram-ID (Zahl!)
KANAL_ID = "@ihr_kanal_name"                 # Ihr Kanal-Link
```

---

## SCHRITT 5: Python installieren & Bot starten

### Option A: Lokaler Computer (zum Testen)

**Windows:**
1. Python herunterladen: https://python.org/downloads
2. CMD öffnen und eingeben:
```
pip install python-telegram-bot==21.6
python bot.py
```

**Mac/Linux:**
```bash
pip3 install python-telegram-bot==21.6
python3 bot.py
```

---

### Option B: Dauerhaft laufen lassen (EMPFOHLEN) — Railway.app (KOSTENLOS)

1. Konto erstellen auf: https://railway.app (mit GitHub)
2. GitHub-Konto erstellen auf: https://github.com (falls nicht vorhanden)
3. Neues Repository erstellen, `bot.py` und `requirements.txt` hochladen
4. Bei Railway: "New Project" → "Deploy from GitHub repo"
5. Umgebungsvariablen setzen:
   - `BOT_TOKEN` = Ihr Token
   - `ADMIN_CHAT_ID` = Ihre ID
   - `KANAL_ID` = Ihr Kanal

**Alternativ: VPS (z.B. Hetzner, ab 4€/Monat)**
```bash
# Auf dem Server:
sudo apt update && sudo apt install python3 python3-pip -y
pip3 install python-telegram-bot==21.6
nohup python3 bot.py &  # Bot läuft im Hintergrund
```

---

## ADMIN-BEFEHLE (nur für Sie sichtbar)

| Befehl | Funktion |
|--------|----------|
| `/admin` | Alle Admin-Befehle anzeigen |
| `/mitarbeiter` | Liste aller registrierten Mitarbeiter |
| `/broadcast Ihre Nachricht` | Nachricht an ALLE Mitarbeiter senden |
| `/dienstplan KW28 \| Details` | Dienstplan im Kanal veröffentlichen |

---

## MITARBEITER-FUNKTIONEN

| Funktion | Was passiert |
|----------|-------------|
| 📄 Lohnabrechnung anfragen | Monat eingeben → Sie erhalten Benachrichtigung |
| 🏖️ Urlaubsantrag | Datum eingeben → Sie genehmigen/ablehnen per Knopfdruck |
| ❓ Frage stellen | Freier Text → Sie können direkt antworten |
| 📅 Dienstplan | Link zum Kanal |

---

## BEI PROBLEMEN

**Bot antwortet nicht:**
- Prüfen Sie ob `python bot.py` läuft
- Token korrekt eingefügt?

**"Unauthorized" Fehler:**
- Token neu von BotFather kopieren

**Kanal-Fehler:**
- Bot muss Admin im Kanal sein
- Kanal-Username korrekt? (mit @)

---

## SUPPORT

Bei Fragen: Diese Anleitung wurde von Claude (Anthropic) erstellt.
Technische Hilfe: Einen Python-Entwickler beauftragen (Upwork, Fiverr).
