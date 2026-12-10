#!/usr/bin/env bash
# fill-ipos-env.sh -- critical-path O1: create the IPOS alerts env file outside Git (owner runs once, in WSL).
#
# Creates ~/.config/ipos-alerts/ipos-alerts.env (mode 600) with every key from ipos-alerts.env.example:
#   - DB_HOST, DB_PORT, DB_DATABASE, DB_USERNAME: fixed values from the house pattern.
#   - DB_PASSWORD: copied from PRIV_IPOS_ALERTS_PW in ki-basis-shared/.env (run setup-priv-ipos-alerts.sh first).
#   - TELEGRAM_BOT_TOKEN: typed by the owner at a hidden prompt.
#   - TELEGRAM_CHAT_ID: read from the bot's getUpdates after the owner sends the bot one message.
#   - TELEGRAM_THREAD_ID: empty (private chat).
#   - TICKVIEW_DATA_DIR: left empty; the compose file sets it.
# Prints no secret. If the file already exists (created by the build without Telegram values),
# it is rewritten with the same DB values plus the Telegram values. Aborts if a token is already set.
set -euo pipefail
SHARED_ENV=/mnt/c/GitDev/ki-basis-shared/.env
DIR="$HOME/.config/ipos-alerts"
OUT="$DIR/ipos-alerts.env"

pw_line=$(grep '^PRIV_IPOS_ALERTS_PW=' "$SHARED_ENV" || true)
if [ -z "$pw_line" ]; then echo "PRIV_IPOS_ALERTS_PW not found in $SHARED_ENV. Run setup-priv-ipos-alerts.sh first." >&2; exit 1; fi
db_pw="${pw_line#PRIV_IPOS_ALERTS_PW=}"
if [ -e "$OUT" ] && grep -q '^TELEGRAM_BOT_TOKEN=.\+' "$OUT"; then echo "Telegram token already set in $OUT. Nothing to do." >&2; exit 1; fi

echo "Step 1: paste the token of your NEW IPOS bot from @BotFather (input is hidden), then press Enter."
read -r -s tg_token; echo
if ! printf '%s' "$tg_token" | grep -Eq '^[0-9]+:[A-Za-z0-9_-]{30,}$'; then echo "That does not look like a bot token." >&2; exit 1; fi

echo "Step 2: open Telegram, send your new bot any message (for example: hi), then press Enter here."
read -r _
chat_id=$(curl -fsS "https://api.telegram.org/bot${tg_token}/getUpdates" \
  | python3 -c 'import json,sys; r=json.load(sys.stdin).get("result",[]); ids=[u["message"]["chat"]["id"] for u in r if "message" in u]; print(ids[-1] if ids else "")')
if [ -z "$chat_id" ]; then echo "No message found. Send the bot a message and run this script again." >&2; exit 1; fi

mkdir -p "$DIR"; chmod 700 "$DIR"
umask 077
cat > "$OUT" <<EOF
DB_HOST=postgres
DB_PORT=5432
DB_DATABASE=priv_ipos_alerts
DB_USERNAME=priv_ipos_alerts_app
DB_PASSWORD=${db_pw}
TELEGRAM_BOT_TOKEN=${tg_token}
TELEGRAM_CHAT_ID=${chat_id}
TELEGRAM_THREAD_ID=
TICKVIEW_DATA_DIR=
EOF
chmod 600 "$OUT"
echo "Written: $OUT (mode 600). Values are not shown. Chat id found: yes."
