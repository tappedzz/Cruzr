#!/usr/bin/env python3
"""Scrape used-car listings from sgcarmart.com into data/sgcarmart_listings.json.

sgcarmart pages are server-rendered by Next.js and embed their data as an
RSC "flight" stream inside self.__next_f.push([1,"..."]) script tags. Both
the listing pages (compact card records: id, link, price, date, mileage...)
and the detail pages (full records: omv, arf, dereg value, road tax, COE,
owners, features, accessories, dealer & contacts...) carry structured JSON,
so everything is extracted with a flight-stream parser — no LLM cleanup.

  1. List: GET /used_cars/listing.php?BRSR=<offset>&ORD=2 (20 cars per page).
  2. Detail: GET each car's /used-cars/info/<slug>-<id>/ page.
  3. Output: newest 50 cars (by advert id), one flat record per car.

Usage: python3 scripts/scrape_sgcarmart.py [N]   (N = number of listings, default 50)
"""
import argparse
import html as html_mod
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
import ssl, certifi

ctx = ssl.create_default_context(cafile=certifi.where())

LISTING_URL = "https://www.sgcarmart.com/used_cars/listing.php?BRSR={offset}&ORD=2"
CARS_PER_PAGE = 20
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36")
OUT = Path(__file__).resolve().parent.parent / "data" / "sgcarmart_listings.json"


# --------------------------------------------------------------------------
# HTTP + flight-stream parsing
# --------------------------------------------------------------------------

def get(url, retries=3):
    """GET a page (following redirects), returning the HTML body."""
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Language": "en-SG,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"  attempt {attempt}/{retries} failed: {exc}")
            if attempt == retries:
                raise
            time.sleep(2)


def flight_stream(page_html):
    """Join the escaped RSC flight chunks into one text stream."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)',
                        page_html)
    if not chunks:
        raise ValueError("no RSC flight stream found in page")
    return "".join(json.loads(chunk) for chunk in chunks)


def extract_json(text, start):
    """Parse the JSON value starting at text[start] ('{' or '['), using a
    depth scan that skips string literals. Returns (value, end)."""
    depth, in_string, escaped = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch in "{[":
                depth += 1
            elif ch in "}]":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start:i + 1]), i + 1
    raise ValueError("unbalanced JSON value")


def find_objects(stream, marker):
    """Yield every JSON object in the stream whose text starts with
    `marker` (e.g. '{"id":1522438,"link"')."""
    for match in re.finditer(re.escape(marker), stream):
        try:
            value, _ = extract_json(stream, match.start())
        except (ValueError, json.JSONDecodeError):
            continue
        yield value


def clean_text(value):
    """Undo flight-stream escaping: '$$' marks a literal '$'; strip HTML tags
    and entities."""
    if value is None:
        return None
    text = value.replace("$$", "$")
    text = re.sub(r"<[^>]+>", "", text)
    return html_mod.unescape(text).strip()


# --------------------------------------------------------------------------
# Listing page
# --------------------------------------------------------------------------

def extract_listing_cards(stream):
    """Car card records from a listing page (duplicates removed, keeping
    first occurrence, in page order)."""
    cards, seen = [], set()
    for card in find_objects(
            stream, '{"id":'):
        if not (isinstance(card.get("id"), int)
                and str(card.get("link") or "").startswith(
                    "https://www.sgcarmart.com/used-cars/info/")
                and "dealer_code" in card):
            continue
        if card["id"] in seen:
            continue
        seen.add(card["id"])
        cards.append(card)
    return cards


# --------------------------------------------------------------------------
# Detail page
# --------------------------------------------------------------------------

def merge_records(objects):
    """Merge dicts left to right: the first non-null occurrence of each key
    wins."""
    merged = {}
    for obj in objects:
        for key, value in obj.items():
            if merged.get(key) is None:
                merged[key] = value
    return merged


def parse_refs(stream):
    """Build a map of RSC reference ids -> parsed values from the stream's
    "id:<json>" chunk lines (e.g. '15d:{"text":"SUV",...}')."""
    refs = {}
    for match in re.finditer(r"(?m)^([0-9a-f]+):", stream):
        try:
            refs[match.group(1)], _ = extract_json(stream, match.end())
        except (ValueError, json.JSONDecodeError):
            continue
    return refs


def unref(value, refs, depth=0):
    """Resolve a flight value: "$15d" references a chunk by id, and some
    values are inline {"text": ...} label objects; keep the text."""
    if depth < 5 and isinstance(value, str):
        ref = re.fullmatch(r"\$([0-9a-f]+)", value)
        if ref and ref.group(1) in refs:
            return unref(refs[ref.group(1)], refs, depth + 1)
    if isinstance(value, dict) and "text" in value:
        return value["text"]
    return value


def extract_contacts(stream):
    """The dealer's contact_info array, normalized to flat records. It also
    appears JSON-escaped inside string fields, so try the escaped form as
    well. Multiple occurrences exist (empty ones included); prefer the first
    non-empty one."""
    best = []
    for pattern in r'"contact_info":\[', r'\\"contact_info\\":\[':
        for match in re.finditer(pattern, stream):
            try:
                raw, _ = extract_json(
                    stream, stream.index("[", match.start()))
            except (ValueError, json.JSONDecodeError):
                continue
            flat = flatten_contacts(raw)
            if flat:
                return flat
            best = best or flat
    return best


def flatten_contacts(raw):
    """contact_info comes in two shapes: a flat list of records, or grouped
    by department (units -> contact_list). Normalize to one flat list."""
    flat = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        if "units" in entry:
            for unit in entry.get("units") or []:
                flat.extend(unit.get("contact_list") or [])
        elif "contact_list" in entry:
            flat.extend(entry["contact_list"])
        else:
            flat.append(entry)
    return flat


def extract_detail(stream, aid):
    """Assemble the flat record for one car from its detail page. Car data
    is split across several records keyed by "aid" (page-top card, full car
    record, financing summary...), which are merged into one."""
    info = merge_records([obj for obj in find_objects(stream, '{"aid":')
                          if obj.get("aid") == aid])
    if not info:
        return {}
    dealer = next((obj["data"] for obj in find_objects(
        stream, '{"success":true,"data":')
        if isinstance(obj.get("data"), dict) and obj["data"].get("dealer_name")),
        None)
    contacts = extract_contacts(stream)
    refs = parse_refs(stream)

    def s(text):  # cleaned scalar
        return clean_text(unref(text, refs)) if isinstance(text, str) \
            else unref(text, refs)

    category = []
    raw_category = info.get("category")
    if raw_category:
        labels = (re.findall(r">([^<>]+)</a>", raw_category)
                  if isinstance(raw_category, str) else [raw_category])
        category = [html_mod.unescape(str(label)).strip() for label in labels]

    contact_records = [
        {"contact_person": c.get("contact_person"),
         "contact_number": c.get("phone_display") or c.get("contact_number")
         or c.get("contact_no") or c.get("phone")}
        for c in contacts
        if c.get("contact_person") and (c.get("phone") or c.get("phone_display")
                                        or c.get("contact_number") or c.get("contact_no"))]

    dealer_record = {}
    if dealer:
        phones = [p.get("phone_display") or p.get("phone")
                  for p in dealer.get("phone_info") or []]
        profile = next((v.get("value") for v in
                        (dealer.get("view_info") or {}).get("list") or []
                        if v.get("title") == "Company Profile"), None)
        dealer_record = {
            "name": dealer.get("dealer_name"),
            "description": clean_text(dealer.get("description") or "") or None,
            "address": dealer.get("address"),
            "postal": dealer.get("postal"),
            "website": dealer.get("website") or None,
            "phones": phones or None,
            "profile_url": profile,
        }

    url = info.get("link") or ""
    return {
        "make": info.get("make"),
        "model": info.get("model"),
        "car_model": s(info.get("car_model")),
        "type_of_vehicle": s(info.get("type_of_vehicle")),
        "category": category,
        "status": s(info.get("status")),
        "price": s(info.get("price")),
        "depreciation": s(info.get("depreciation")),
        "coe": s(info.get("coe")),
        "coe_left": s(info.get("coe_left")),
        "reg_date": s(info.get("reg_date")),
        "original_reg_date": s(info.get("original_reg_date")),
        "lifespan": s(info.get("lifespan")),
        "manufactured": info.get("manufactured"),
        "mileage": s(info.get("mileage")),
        "road_tax": s(info.get("road_tax")),
        "dereg_value": s(info.get("dereg_value")),
        "omv": s(info.get("omv")),
        "arf": s(info.get("arf")),
        "engine_cap": s(info.get("engine_cap")),
        "drive_range": s(info.get("drive_range")),
        "fuel_type": s(info.get("fuel_type")),
        "transmission": s(info.get("transmission")),
        "power": s(info.get("power")),
        "curb_weight": s(info.get("curb_weight")),
        "no_of_owners": s(info.get("owners") or info.get("owner")),
        "electric_motor": s(info.get("electric_motor")),
        "warranty": s(info.get("warranty")),
        "sta_evaluation": s(info.get("sta_evaluation") or info.get("sta_graded")),
        "features": s(info.get("features")),
        "accessories": s(info.get("accessories")),
        "description": s(info.get("description")),
        "median_price_text": s(info.get("median_price_text")),
        "posted_on": s(info.get("posted_on")),
        "updated_on": s(info.get("updated_on")),
        "image": info.get("image"),
        "dealer": dealer_record,
        "contacts": contact_records,
        "url": url.rstrip("/"),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def collect_listing_cards(wanted):
    """Fetch listing pages until `wanted` unique cards are collected."""
    cards, seen = [], set()
    offset, page = 0, 0
    while len(cards) < wanted:
        page += 1
        stream = flight_stream(get(LISTING_URL.format(offset=offset)))
        page_cards = extract_listing_cards(stream)
        new = 0
        for card in page_cards:
            if card["id"] not in seen:
                seen.add(card["id"])
                cards.append(card)
                new += 1
        print(f"  listing page {page} (BRSR={offset}): "
              f"{len(page_cards)} cards ({new} new, {len(cards)} total unique)")
        if not page_cards:
            break
        offset += CARS_PER_PAGE
        time.sleep(1)  # be polite
    return cards[:wanted]


def main(number=50):
    cards = collect_listing_cards(number)
    cards.sort(key=lambda c: c["id"], reverse=True)  # newest advert id first
    cards = cards[:number]
    print(f"Collected {len(cards)} unique listing cards")

    records = []
    for index, card in enumerate(cards, 1):
        url = card["link"]
        print(f"[{index}/{len(cards)}] Fetching {card['id']} ({card['car_model']})...")
        detail = extract_detail(flight_stream(get(url)), card["id"])
        if not detail:
            print(f"  WARNING: no detail record found for {card['id']}")
        records.append(detail)
        time.sleep(1)  # be polite

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as file:
        json.dump(records, file, indent=2, ensure_ascii=False)
    print(f"Done: {len(records)} listings -> {OUT}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("n", nargs="?", type=int, default=50,
                        help="number of listings to scrape (default: 50)")
    main(parser.parse_args().n)
