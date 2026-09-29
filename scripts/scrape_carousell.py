#!/usr/bin/env python3
"""Scrape used-car listings from Carousell.sg into data/carousell_listings.json.

  1. Bootstrap: GET the category page once to obtain anonymous cookies and
     the CSRF token embedded in its app-state JSON.
  2. List: POST to Carousell's internal search API
     (/aps/cf/1.0/certified-search/), filtered to the used-cars collection
     (id 1173). Sort type 3 is Carousell's "recent" ordering — by bump
     recency, i.e. the same order a visitor sees on the sorted category
     page. (Note: despite the UI label, it is bump recency, not listing
     creation time.) Each response returns 40 cards plus an opaque session
     token; chaining that token pages through the full result set.
  3. Detail: GET each listing's page for the full record (description,
     specifications, financials, seller info, ...).

Usage: python3 scripts/scrape_carousell.py [N]   (N = number of listings, default 50)
"""
import argparse
import http.cookiejar
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CATEGORY_URL = "https://www.carousell.sg/categories/cars-32/used-cars-singapore-1173/"
SEARCH_URL = ("https://www.carousell.sg/aps/cf/1.0/certified-search/"
              "?includeCClientId=true&l=en")
COLLECTION_ID = "1173"  # used-cars-singapore
COUNTRY_ID = "1880251"  # Singapore geoname id
SORT_RECENT = 3         # sort by bump recency (Carousell's "recent" view)
CARDS_PER_PAGE = 40
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36")
OUT = Path(__file__).resolve().parent.parent / "data" / "carousell_listings.json"


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------

def bootstrap():
    """Fetch the category page; return (cookie_header, csrf_token).

    The page embeds both the cookies the search API expects (_t/_t2, _csrf)
    and a matching CSRF token in its app-state JSON.
    """
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", UA)]
    with opener.open(CATEGORY_URL, timeout=60) as resp:
        html = resp.read().decode("utf-8", errors="replace")
    csrf = parse_state(html)["Application"]["csrfToken"]
    return "; ".join(f"{c.name}={c.value}" for c in jar), csrf


def get(url, retries=3):
    """GET a page, returning the HTML body."""
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"  attempt {attempt}/{retries} failed: {exc}")
            if attempt == retries:
                raise
            time.sleep(2)


def search_page(session, cookies, csrf, retries=3):
    """Fetch one page of CARDS_PER_PAGE cards from the search API.

    `session` is the opaque token returned by the previous page (None
    starts a fresh search). Returns (cards, next_session, has_more).
    """
    body = {
        "count": {"value": CARDS_PER_PAGE},
        "countryId": {"value": COUNTRY_ID},
        "filterMetadata": {"value": "eyJzIjoiIn0="},  # base64 of {"s":""}
        "filters": [{"enforce": True, "fieldName": "collections",
                     "idsOrKeywords": {"value": [COLLECTION_ID]}}],
        "query": {"enforce": True, "queryString": ""},
        "searchFilterOptions": {"includeFieldsetString": True,
                                "includeFilterBubble": True},
        "sort": {"enforce": True, "type": SORT_RECENT},
        "uiInfoOptions": {"includeCtaButton": True, "includeHeader": False,
                          "includeHeaderBanner": True, "includeTab": True,
                          "includeValuePropositionRibbon": True},
    }
    if session:
        body["session"] = {"value": session}
    headers = {
        "Content-Type": "application/json",
        "Accept": "*/*",
        "Origin": "https://www.carousell.sg",
        "Referer": CATEGORY_URL,
        "csrf-token": csrf,
        "Cookie": cookies,
        "User-Agent": UA,
        "x-request-id": "scrapecarousell01",
    }
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(SEARCH_URL, data=json.dumps(body).encode(),
                                         method="POST", headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data.get("results") or [], data.get("session"), bool(
                (data.get("pagination") or {}).get("hasMore"))
        except Exception as exc:
            print(f"  attempt {attempt}/{retries} failed: {exc}")
            if attempt == retries:
                raise
            time.sleep(2)


def parse_state(html):
    """Extract the app-state JSON blob from a <script type="application/json">
    tag."""
    for match in re.finditer(r'<script type="application/json">(.*?)</script>',
                             html, re.S):
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if "Application" in data or "Listing" in data:
            return data
    raise ValueError("no app-state JSON found in page")


# --------------------------------------------------------------------------
# Card extraction (search results)
# --------------------------------------------------------------------------

def text_of(components, component):
    """First stringContent of the given component type in a card section."""
    for c in components or []:
        if c.get("component") == component:
            return c.get("stringContent")
    return None


def extract_card(entry):
    """Flatten one search-result card into a dict.

    Card attributes without an icon are positional: the first is COE time
    left, the second is mileage. Iconed attributes are keyed by icon.
    """
    card = entry["listingCard"]
    attrs = {}
    positional = []
    for attr in card.get("attributes") or []:
        icon = (attr.get("iconName") or {}).get("value") or ""
        if "depre" in icon:
            attrs["depreciation"] = attr["content"]
        elif "calendar" in icon:
            attrs["reg_date"] = attr["content"]
        else:
            positional.append(attr["content"])
    if positional:
        for content in positional:
            if "km" in content.lower():
                attrs.setdefault("mileage", content)
            else:
                attrs.setdefault("coe_left", content)

    bumped_at = None
    for component in card.get("aboveFold") or []:
        stamp = component.get("timestampContent")
        if stamp:
            bumped_at = datetime.fromtimestamp(stamp["seconds"], tz=timezone.utc) \
                .strftime("%Y-%m-%dT%H:%M:%SZ")

    seller = card.get("seller") or {}
    listing_id = int(card["id"])
    return {
        "listing_id": listing_id,
        "url": f"https://www.carousell.sg/p/-{listing_id}",
        "title": text_of(card.get("belowFold"), "header_1") or card.get("title"),
        "price": text_of(card.get("belowFold"), "header_2"),
        "reg_date": attrs.get("reg_date"),
        "coe_left": attrs.get("coe_left"),
        "mileage": attrs.get("mileage"),
        "depreciation": attrs.get("depreciation"),
        "likes_count": card.get("likesCount"),
        "bumped_at": bumped_at,
        "seller": {"username": seller.get("username"),
                   "type": seller.get("sellerType")},
        "photos": [media["photoItem"]["url"]
                   for media in card.get("media") or [] if media.get("photoItem")],
    }


def collect_recent_cards(wanted, cookies, csrf):
    """Page through the search API (most recently bumped first) until
    `wanted` unique cards are collected. Returns cards in API order."""
    cards, seen = [], set()
    session, has_more = None, True
    page = 0
    while len(cards) < wanted and has_more:
        page += 1
        results, session, has_more = search_page(session, cookies, csrf)
        new = 0
        for entry in results:
            card = extract_card(entry)
            if card["listing_id"] not in seen:
                seen.add(card["listing_id"])
                cards.append(card)
                new += 1
        print(f"  search page {page}: {len(results)} cards "
              f"({new} new, {len(cards)} total unique)")
        time.sleep(1)  # be polite
    return cards[:wanted]


# --------------------------------------------------------------------------
# Detail extraction (listing pages)
# --------------------------------------------------------------------------

def slugify_header(header):
    """'Engine Capacity (cc)' -> 'engine_capacity_cc'"""
    return re.sub(r"[^a-z0-9]+", "_", header.lower()).strip("_")


def extract_fieldset(state, field):
    """One detail-page panel (field_specifications / field_financials) as
    {slugified_label: value}."""
    panel = (state.get("Fieldset", {}).get("fieldsetMap", {})
                  .get("listing", {}).get("fieldsMap", {}).get(field, {}))
    items = (panel.get("ui_rules") or {}).get("items") or []
    return {slugify_header(item["header"]): item["text"]
            for item in items if item.get("header") and item.get("text")}


def extract_detail(state, listing_id):
    """Flatten the detail-page record for one listing; {} if not present."""
    raw = (state.get("Listing", {}).get("listingsMap") or {}).get(str(listing_id))
    if not raw:
        return {}
    seller = raw.get("seller") or {}
    flags = raw.get("flags") or {}
    smart = {attr["key"]: attr["raw_value"] for attr in
             (state.get("Listing", {}).get("listingsSmartAttributesMap") or {})
             .get(str(listing_id), [])}
    return {
        "make": smart.get("make"),
        "model": smart.get("model"),
        "transmission": smart.get("transmission"),
        "owner_count": smart.get("owner_count"),
        "vehicle_age_years": smart.get("vehicle_age"),
        "monthly_installment": smart.get("monthly_installment"),
        "specifications": extract_fieldset(state, "field_specifications"),
        "financials": extract_fieldset(state, "field_financials"),
        "description": raw.get("description"),
        "status": raw.get("status"),
        "condition": raw.get("condition"),
        "time_created": raw.get("time_created"),
        "last_modified": raw.get("last_modified"),
        "expiry_date": raw.get("expiry_date"),
        "likes_count": raw.get("likes_count"),
        "price_value": raw.get("price"),
        "currency": raw.get("currency_code"),
        "location": (raw.get("marketplace") or {}).get("name"),
        "seller": {
            "username": seller.get("username"),
            "feedback_score": flags.get("feedback_score"),
            "feedback_count": flags.get("feedback_count"),
            "seller_type": flags.get("seller_type"),
        },
    }


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main(number=50):
    print("Bootstrapping anonymous cookies + CSRF token...")
    cookies, csrf = bootstrap()

    print(f"Collecting the {number} most recently bumped listing cards...")
    cards = collect_recent_cards(number, cookies, csrf)
    print(f"Got {len(cards)} unique cards (ordered by bump recency)")

    records = []
    for index, card in enumerate(cards, 1):
        print(f"[{index}/{len(cards)}] Fetching listing {card['listing_id']} "
              f"({card['title'] or ''})...")
        state = parse_state(get(card["url"]))
        detail = extract_detail(state, card["listing_id"])
        if not detail:
            print(f"  WARNING: no detail record found for {card['listing_id']}")
        records.append({**card, **detail})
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
