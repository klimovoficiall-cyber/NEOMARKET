import json
import re
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

HISTORY_URL = "https://raw.githubusercontent.com/standoffmarkettracker-design/standoff2-market-tracker/main/price_history_real_2.json"
SKINS_URL = "https://raw.githubusercontent.com/AnatomikPerq/outfit-prices/main/skins.json"
PRICES_URL = "https://raw.githubusercontent.com/AnatomikPerq/outfit-prices/data/prices.json"
OUT = "data/market-history.json"

def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "NEOMARKET-market-analytics/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))

def norm(value):
    return re.sub(r"[^a-z0-9а-яё]+", "", str(value).lower())

def parse_history(raw):
    result = {}
    for item_name, series in raw.items():
        if not isinstance(series, dict):
            continue
        monthly = {}
        for date_text, value in series.items():
            try:
                date = datetime.fromisoformat(str(date_text).replace("Z", "+00:00"))
                price = float(value)
                if price <= 0:
                    continue
                month = date.strftime("%Y-%m")
                previous = monthly.get(month)
                if previous is None or date > previous[0]:
                    monthly[month] = (date, round(price, 4))
            except (TypeError, ValueError):
                continue
        if monthly:
            result[norm(item_name)] = (item_name, [
                {"month": month, "price": pair[1]}
                for month, pair in sorted(monthly.items())
            ])
    return result

def main():
    raw_history = get_json(HISTORY_URL)
    skins = get_json(SKINS_URL)
    prices = get_json(PRICES_URL)
    history = parse_history(raw_history)
    items = {}
    matched = 0
    for skin in skins:
        if not isinstance(skin, dict) or not skin.get("id") or not skin.get("name"):
            continue
        found = history.get(norm(skin["name"]))
        if not found:
            continue
        matched += 1
        items[str(skin["id"])] = {
            "name": skin["name"],
            "history": found[1],
            "historyName": found[0]
        }
    payload = {
        "version": 1,
        "updated": datetime.now(timezone.utc).isoformat(),
        "historySource": HISTORY_URL,
        "historyItems": len(history),
        "matchedItems": matched,
        "items": items
    }
    import os
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, separators=(",", ":"))
    print(f"Built {OUT}: {matched} matched items from {len(history)} historical names; current feed timestamp: {prices.get('updated', 'unknown')}")

if __name__ == "__main__":
    main()
