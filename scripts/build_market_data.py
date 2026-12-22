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
DAILY_SNAPSHOTS = "data/market-daily-snapshots.json"
DAILY_HISTORY = "data/market-daily-history.json"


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


def load_daily_snapshots():
    try:
        with open(DAILY_SNAPSHOTS, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data.get("days", {}) if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main():
    raw_history = get_json(HISTORY_URL)
    skins = get_json(SKINS_URL)
    feed = get_json(PRICES_URL)
    history = parse_history(raw_history)

    # Save daily quotes for every listed item. This gradually builds genuine
    # history without inventing missing past prices.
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
    days = load_daily_snapshots()
    day_key = now.strftime("%Y-%m-%d")
    days[day_key] = {"capturedAt": feed.get("updated") or now.isoformat(), "prices": valid_prices}
    days = dict(sorted(days.items())[-400:])
    # Derive monthly points from the latest daily quote in each month.
    for day, snapshot in sorted(days.items()):
        months[day[:7]] = {"capturedAt": snapshot.get("capturedAt"), "prices": snapshot.get("prices", {})}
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

    daily_items = {}
    for item_id in items:
        series = []
        for day, snapshot in sorted(days.items()):
            value = snapshot.get("prices", {}).get(item_id)
            if value:
                series.append({"date": day, "price": value})
        if series:
            daily_items[item_id] = {"history": series}

    os.makedirs("data", exist_ok=True)
    with open(DAILY_SNAPSHOTS, "w", encoding="utf-8") as file:
        json.dump({"version": 1, "updated": now.isoformat(), "days": days},
                  file, ensure_ascii=False, separators=(",", ":"))
    with open(DAILY_HISTORY, "w", encoding="utf-8") as file:
        json.dump({"version": 1, "updated": now.isoformat(), "items": daily_items},
                  file, ensure_ascii=False, separators=(",", ":"))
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
        f"{len(history)} archived names; {len(months)} monthly snapshots; {len(days)} daily snapshots; "
        f"current feed timestamp: {feed.get('updated', 'unknown')}"
    )


if __name__ == "__main__":
    main()
