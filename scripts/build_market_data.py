import json
import os
import re
import urllib.request
from datetime import datetime, timezone

HISTORY_URL = "https://raw.githubusercontent.com/standoffmarkettracker-design/standoff2-market-tracker/main/price_history_real_2.json"
SKINS_URL = "https://raw.githubusercontent.com/AnatomikPerq/outfit-prices/main/skins.json"
PRICES_URL = "https://raw.githubusercontent.com/AnatomikPerq/outfit-prices/data/prices.json"
OUT = "data/market-history.json"
SNAPSHOTS = "data/market-snapshots.json"


def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "NEOMARKET-market-analytics/2.0"})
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
            result[norm(item_name)] = (item_name, {
                month: pair[1] for month, pair in sorted(monthly.items())
            })
    return result


def load_snapshots():
    try:
        with open(SNAPSHOTS, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data.get("months", {}) if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main():
    raw_history = get_json(HISTORY_URL)
    skins = get_json(SKINS_URL)
    feed = get_json(PRICES_URL)
    history = parse_history(raw_history)

    # Keep one latest market snapshot per month. This gradually builds history
    # for items missing from the older community history archive.
    now = datetime.now(timezone.utc)
    month_key = now.strftime("%Y-%m")
    months = load_snapshots()
    prices = feed.get("prices", {})
    valid_prices = {}
    for item_id, value in prices.items():
        try:
            price = round(float(value), 4)
            if price > 0:
                valid_prices[str(item_id)] = price
        except (TypeError, ValueError):
            continue
    months[month_key] = {
        "capturedAt": feed.get("updated") or now.isoformat(),
        "prices": valid_prices
    }
    # Keep a rolling five-year monthly archive.
    months = dict(sorted(months.items())[-60:])

    items = {}
    matched = 0
    for skin in skins:
        if not isinstance(skin, dict) or not skin.get("id") or not skin.get("name"):
            continue
        item_id = str(skin["id"])
        found = history.get(norm(skin["name"]))
        points = dict(found[1]) if found else {}
        history_name = found[0] if found else None

        # Monthly snapshots override the current month from the historical archive
        # and fill gaps for every item that has a live quote.
        for month, snapshot in months.items():
            value = snapshot.get("prices", {}).get(item_id)
            if value:
                points[month] = value

        ordered = [{"month": month, "price": price} for month, price in sorted(points.items())]
        if ordered:
            matched += 1
        entry = {"name": skin["name"], "history": ordered}
        if history_name:
            entry["historyName"] = history_name
        items[item_id] = entry

    os.makedirs("data", exist_ok=True)
    with open(SNAPSHOTS, "w", encoding="utf-8") as file:
        json.dump({"version": 1, "updated": now.isoformat(), "months": months},
                  file, ensure_ascii=False, separators=(",", ":"))

    payload = {
        "version": 2,
        "updated": now.isoformat(),
        "historySource": HISTORY_URL,
        "snapshotSource": PRICES_URL,
        "historyItems": len(history),
        "matchedItems": matched,
        "catalogItems": len(items),
        "snapshotMonths": len(months),
        "items": items
    }
    with open(OUT, "w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, separators=(",", ":"))

    print(
        f"Built {OUT}: {matched}/{len(items)} catalog items have history; "
        f"{len(history)} archived names; {len(months)} monthly snapshots; "
        f"current feed timestamp: {feed.get('updated', 'unknown')}"
    )


if __name__ == "__main__":
    main()
