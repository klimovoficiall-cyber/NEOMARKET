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
CATALOG_URL = "https://raw.githubusercontent.com/standoffmarkettracker-design/standoff2-market-tracker/main/collections.json"
CASES_URL = "https://raw.githubusercontent.com/standoffmarkettracker-design/standoff2-market-tracker/main/cases.json"
ITEMS_META_URL = "https://raw.githubusercontent.com/standoffmarkettracker-design/standoff2-market-tracker/main/items.json"
CATALOG_OUT = "data/market-catalog.json"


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


def classify_item(name, item_type=None, container_type=None):
    text = str(name)
    source_type = str(item_type or container_type or "").strip()
    if source_type in ("Box", "Weapon Crate", "Case", "Weapon Case", "Event Case",
                       "Sticker Pack", "Major 2024 Sticker Pack", "Graffiti Pack",
                       "Charm Pack", "Gloves Case", "Knife Case", "Gift Case",
                       "Tactical Box", "Gift Box", "Fragment", "Knife Case"):
        labels = {
            "Box": "Боксы", "Weapon Crate": "Оружейные ящики", "Case": "Кейсы",
            "Weapon Case": "Кейсы с оружием", "Event Case": "Ивент-кейсы",
            "Sticker Pack": "Стикерпаки", "Major 2024 Sticker Pack": "Стикерпаки",
            "Graffiti Pack": "Паки граффити", "Charm Pack": "Наборы брелоков",
            "Gloves Case": "Кейсы с перчатками", "Knife Case": "Кейсы с ножами",
            "Gift Case": "Подарочные кейсы", "Tactical Box": "Тактические боксы",
            "Gift Box": "Подарочные боксы", "Fragment": "Фрагменты"
        }
        label = labels.get(source_type, "Контейнеры")
        return "container", "container-" + norm(source_type), label, ""
    if source_type == "Knife":
        return "knife", "knives", "Ножи", ""
    if source_type == "Gloves":
        return "gloves", "gloves", "Перчатки", ""
    if source_type == "Sticker":
        return "sticker", "stickers", "Стикеры", ""
    if source_type == "Sticker Pack":
        return "container", "container-sticker-pack", "Стикерпаки", ""
    if source_type == "Graffiti":
        return "graffiti", "graffiti", "Граффити", ""
    if source_type == "Graffiti Pack":
        return "container", "container-graffiti-pack", "Паки граффити", ""
    if source_type == "Charm":
        return "charm", "charms", "Брелоки", ""
    if source_type == "Charm Pack":
        return "container", "container-charm-pack", "Наборы брелоков", ""
    if source_type == "Agent":
        return "agent", "agents", "Персонажи", ""
    if source_type == "Gift Box":
        return "container", "container-gift-box", "Подарочные боксы", ""
    lower = text.lower()
    if lower.startswith(("he grenade", "smoke grenade", "flash grenade", "molotov", "incendiary")):
        weapon = text.split('"')[0].strip().split()[0]
        return "grenade", "grenades", "Гранаты", weapon
    if source_type == "Weapon Skin" or not source_type:
        weapon = text.split('"')[0].strip().split()[0] if text.strip() else ""
        if weapon:
            return "weapon", "weapon-" + norm(weapon), "Оружие · " + weapon, weapon
    return "other", "other", "Прочее", ""

def main():
    raw_history = get_json(HISTORY_URL)
    skins = get_json(SKINS_URL)
    feed = get_json(PRICES_URL)
    collection_map = get_json(CATALOG_URL)
    case_data = get_json(CASES_URL)
    item_meta = get_json(ITEMS_META_URL)
    item_meta_map = {norm(x.get('name', '')): x for x in item_meta if isinstance(x, dict) and x.get('name')}
    case_entries = case_data.get("cases", []) if isinstance(case_data, dict) else []
    rarity_votes = {}
    for case in case_entries:
        for rarity, drops in (case.get("items") or {}).items():
            for drop in drops or []:
                key = norm(drop.get("name", ""))
                if key:
                    rarity_votes.setdefault(key, {}).setdefault(rarity, 0)
                    rarity_votes[key][rarity] += 1
    rarity_map = {key: max(votes, key=votes.get) for key, votes in rarity_votes.items()}
    collection_map = {norm(name): value for name, value in collection_map.items()}
    container_items = []
    for case in case_entries:
        name = case.get("name")
        price = case.get("price")
        if not name or not price or float(price) <= 0:
            continue
        item_id = "container-" + norm(name)
        kind, category_key, category_label, weapon = classify_item(name, case.get("type"), case.get("type"))
        container_items.append({
            "id": item_id, "name": name, "price": round(float(price), 4),
            "rarity": None, "collection": case.get("collection") or "",
            "kind": kind, "categoryKey": category_key, "categoryLabel": category_label,
            "weapon": weapon, "containerType": case.get("type") or ""
        })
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
    for container in container_items:
        valid_prices[container["id"]] = container["price"]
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
        kind, category_key, category_label, weapon = classify_item(skin["name"])
        entry = {"name": skin["name"], "history": ordered}
        if history_name:
            entry["historyName"] = history_name
        items[item_id] = entry

    catalog_items = []
    for skin in skins:
        if not isinstance(skin, dict) or not skin.get("id") or not skin.get("name"):
            continue
        name = skin["name"]
        meta = item_meta_map.get(norm(name), {})
        kind, category_key, category_label, weapon = classify_item(name, meta.get('type'))
        catalog_items.append({
            "id": str(skin["id"]), "name": name,
            "price": valid_prices.get(str(skin["id"])) or skin.get("price"),
            "rarity": meta.get("rarity") or rarity_map.get(norm(name)),
            "collection": collection_map.get(norm(name), ""),
            "kind": kind, "categoryKey": category_key, "categoryLabel": category_label,
            "weapon": weapon, "sourceType": meta.get("type") or ""
        })
    catalog_items.extend(container_items)
    for container in container_items:
        points = []
        for month, snapshot in sorted(months.items()):
            value = snapshot.get("prices", {}).get(container["id"])
            if value:
                points.append({"month": month, "price": value})
        items[container["id"]] = {"name": container["name"], "history": points}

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
    with open(CATALOG_OUT, "w", encoding="utf-8") as file:
        json.dump({"version": 1, "updated": now.isoformat(), "items": catalog_items}, file, ensure_ascii=False, separators=(",", ":"))

    print(
        f"Built {OUT}: {matched}/{len(items)} catalog items have history; "
        f"{len(history)} archived names; {len(months)} monthly snapshots; {len(days)} daily snapshots; "
        f"{len(container_items)} containers; {len(catalog_items)} catalog entries; "
        f"current feed timestamp: {feed.get('updated', 'unknown')}"
    )


if __name__ == "__main__":
    main()
