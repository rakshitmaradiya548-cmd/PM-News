"""
Results Announcement Alert
Checks NSE's corporate announcements feed every time it runs, looks for
"Financial Results" declarations from Nifty 500 companies, and sends new
ones to Telegram. Remembers what it already sent (using seen_announcements.json,
committed back to the repo) so you don't get duplicate alerts.
"""

import os
import json
import requests

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

NSE_ANNOUNCEMENTS_URL = "https://www.nseindia.com/api/corporate-announcements?index=equities"
NSE_LIST_URL = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
SEEN_FILE = "seen_announcements.json"

# NSE blocks requests that don't look like a real browser - these headers
# mimic a genuine browser visit as closely as possible
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
}


def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text}
    try:
        response = requests.post(url, data=payload, timeout=10)
        if response.status_code != 200:
            print(f"Telegram send failed: {response.text}")
    except Exception as e:
        print(f"Telegram error: {e}")


def get_nifty500_symbols():
    try:
        import pandas as pd
        response = requests.get(NSE_LIST_URL, headers=HEADERS, timeout=10)
        response.raise_for_status()
        with open("nifty500_raw.csv", "wb") as f:
            f.write(response.content)
        df = pd.read_csv("nifty500_raw.csv")
        return set(df["Symbol"].tolist())
    except Exception as e:
        print(f"Could not load Nifty 500 list: {e}")
        return set()


def load_seen_announcements():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen_announcements(seen_set):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen_set), f)


def fetch_announcements():
    try:
        # NSE often requires an initial visit to set session cookies before
        # the API will respond properly
        session = requests.Session()
        session.headers.update(HEADERS)
        session.get("https://www.nseindia.com", timeout=10)  # warms up cookies
        response = session.get(NSE_ANNOUNCEMENTS_URL, timeout=15)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Failed to fetch NSE announcements: {e}")
        return []


if __name__ == "__main__":
    nifty500_symbols = get_nifty500_symbols()
    seen = load_seen_announcements()
    announcements = fetch_announcements()

    if not announcements:
        print("No announcements fetched (or NSE blocked the request). Exiting.")
        exit()

    new_alerts = 0
    for item in announcements:
        symbol = item.get("symbol", "")
        subject = item.get("subject", "") or item.get("desc", "")
        announcement_id = f"{symbol}_{item.get('an_dt', '')}_{subject}"

        if symbol not in nifty500_symbols:
            continue
        if "financial result" not in subject.lower() and "result" not in subject.lower():
            continue
        if announcement_id in seen:
            continue

        message = f"📢 RESULTS DECLARED: {symbol}\n\n{subject}\n\nTime: {item.get('an_dt', 'N/A')}"
        send_telegram_message(message)
        seen.add(announcement_id)
        new_alerts += 1
        print(f"Sent alert for {symbol}")

    save_seen_announcements(seen)
    print(f"Done. {new_alerts} new results announcement(s) sent.")
