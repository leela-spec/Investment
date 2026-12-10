# TickView notification code (Telegram, webhook)

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## tickview/services/notify.py lines 1-83

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/services/notify.py

```python
1: """Odesílání notifikací alertů: Telegram bot a webhook (HTTP POST).
2: 
3: Telegram: token bota a chat id jsou v config.yaml (sekce telegram) – nikdy
4: v kódu ani v databázi. Webhook se posílá jako v TradingView: zpráva, která je
5: platný JSON, jde jako application/json, jinak jako text/plain.
6: """
7: 
8: from typing import Optional
9: 
10: import httpx
11: 
12: from tickview.config import load_config
13: from tickview.logic.alerts import webhook_payload
14: 
15: # Adresa Telegram Bot API (token se doplní do cesty)
16: TELEGRAM_API = "https://api.telegram.org"
17: # Časový limit jednoho odeslání (s) – pomalá služba nesmí blokovat další alerty
18: SEND_TIMEOUT_S = 10.0
19: 
20: 
21: def telegram_settings(config: Optional[dict] = None) -> tuple[str, str]:
22:     """Vrátí (bot_token, chat_id) z config.yaml; chybějící hodnoty jako prázdné řetězce."""
23:     section = (config if config is not None else load_config()).get("telegram") or {}
24:     return str(section.get("bot_token") or "").strip(), str(section.get("chat_id") or "").strip()
25: 
26: 
27: def telegram_configured(config: Optional[dict] = None) -> bool:
28:     """Je Telegram nastavený (token i chat id)?"""
29:     token, chat_id = telegram_settings(config)
30:     return bool(token and chat_id)
31: 
32: 
33: def _api_error(response: httpx.Response) -> str:
34:     # Popis chyby z odpovědi Bot API ({"ok": false, "description": …}), jinak HTTP stav
35:     try:
36:         description = response.json().get("description")
37:     except ValueError:
38:         description = None
39:     return description or f"HTTP {response.status_code}"
40: 
41: 
42: async def send_telegram(client: httpx.AsyncClient, token: str, chat_id: str, text: str) -> None:
43:     """Pošle zprávu přes Telegram bota (sendMessage); chyba vyhodí RuntimeError s popisem.
44: 
45:     Parametry:
46:         client: sdílený HTTP klient.
47:         token: token bota od @BotFather.
48:         chat_id: id chatu / skupiny / kanálu, kam bot píše.
49:         text: text zprávy (Telegram povoluje nejvýš 4096 znaků).
50:     """
51:     response = await client.post(
52:         f"{TELEGRAM_API}/bot{token}/sendMessage",
53:         json={"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": True},
54:         timeout=SEND_TIMEOUT_S,
55:     )
56:     if response.status_code != 200:
57:         raise RuntimeError(f"Telegram: {_api_error(response)}")
58: 
59: 
60: async def find_telegram_chat_id(client: httpx.AsyncClient, token: str) -> Optional[str]:
61:     """Zjistí chat id z poslední zprávy, kterou uživatel poslal botovi (getUpdates).
62: 
63:     Uživatel musí botovi předtím napsat (např. /start); vrací None, když
64:     bot žádnou zprávu nemá. Chyba (neplatný token) vyhodí RuntimeError.
65:     """
66:     response = await client.get(f"{TELEGRAM_API}/bot{token}/getUpdates", timeout=SEND_TIMEOUT_S)
67:     if response.status_code != 200:
68:         raise RuntimeError(f"Telegram: {_api_error(response)}")
69:     # Hledáme od nejnovější aktualizace: zpráva, příspěvek v kanálu nebo úprava zprávy
70:     for update in reversed(response.json().get("result") or []):
71:         for key in ("message", "channel_post", "edited_message", "my_chat_member"):
72:             chat = (update.get(key) or {}).get("chat")
73:             if chat and chat.get("id") is not None:
74:                 return str(chat["id"])
75:     return None
76: 
77: 
78: async def send_webhook(client: httpx.AsyncClient, url: str, message: str) -> None:
79:     """Pošle zprávu alertu HTTP POSTem na webhook; chyba vyhodí RuntimeError s popisem."""
80:     body, content_type = webhook_payload(message)
81:     response = await client.post(url, content=body, headers={"Content-Type": content_type}, timeout=SEND_TIMEOUT_S)
82:     if response.status_code >= 400:
83:         raise RuntimeError(f"Webhook: HTTP {response.status_code}")
```
