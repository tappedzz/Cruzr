import json
import re
import os
import hashlib
import random
from datetime import datetime
from schemas import PLATFORM_FIELD_MAP

DATA_FILE = "data/output/results.json"
USER_INPUT_FILE = "data/output/user_input.json" #new
CAROUSELL_LISTINGS = "data/carousell_listings.json"
SGCARMART_LISTINGS = "data/sgcarmart_listings.json"
AGGREGATED_LISTINGS = "data/aggregated_listings.json"

def load(path=DATA_FILE):
    """Return the JSON data in path, or None if the file is missing,
    unreadable or not valid JSON (e.g. corrupted or hand-edited)."""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None

def get_unique_brands(listings):
    """Return a sorted list of unique car brands found in the listings."""
    brands = set()
    for listing in listings:
        make = listing.get("make")
        if make:
            brands.add(make.strip())
    return sorted(brands)

def save(record, path=DATA_FILE):
    """Save the processed record. Returns (True, "") or (False, reason)."""
    return _write_json(record, path)

def save_user_input(record, path=USER_INPUT_FILE):
    """Save the user's answers. Returns (True, "") or (False, reason)."""
    return _write_json(record, path)

def load_listings():
    listings = load(AGGREGATED_LISTINGS)
    if listings is None:
        carousell_listings = load(CAROUSELL_LISTINGS)
        sgcarmart_listings = load(SGCARMART_LISTINGS)
        carousell_listings = normalize_listings(carousell_listings, "carousell")
        sgcarmart_listings = normalize_listings(sgcarmart_listings, "sgcarmart")
        listings = carousell_listings + sgcarmart_listings
        random.shuffle(listings)
        save(listings, AGGREGATED_LISTINGS)

    return listings

def query(listings, filter_fn):
    raise NotImplementedError

def normalize_listings(raw_listings, platform):
    listings = []
    for raw in raw_listings:
        listing = _normalize_listing(raw, platform)
        listings.append(listing)
    return listings

def _normalize_listing(raw, platform):
    """
    Raw web scraped carousell/sgcarmart listings get normalized
    to fit the LISTING_SCHEMA shape
    """
    mapping = PLATFORM_FIELD_MAP[platform]
    listing = {key: raw.get(key) for key in [
        "make", "model", "transmission", "description", "url"
    ]}
    listing["description"] = _concat_description(listing["description"], raw, platform)
    listing["platform"] = platform
    listing["id"] = _get_id(raw.get("url"))
    listing["title"] = raw.get(mapping["title"])
    listing["car_type"] = raw.get(mapping["car_type"]) if mapping["car_type"] else None
    listing["price"] = _to_number(raw.get(mapping["price"]))
    listing["mileage_km"] = _to_number(raw.get(mapping["mileage_km"]))                         
    listing["reg_date"] = _parse_reg_date(raw)
    listing["coe_left_months"] = _parse_coe_months(raw.get(mapping["coe_left_months"]))             
    listing["depreciation_yr"] = _to_number(raw.get(mapping["depreciation_yr"])) 
    listing["owners"] = _to_number(raw.get(mapping["owners"]))
    listing["fuel_type"] = _normalize_fuel_type(raw.get(mapping["fuel_type"]))
    photos = raw.get("photos") or []
    url = photos[0] if photos else raw.get("image")
    listing["image_url"] = url if url else None 

    return listing

def _concat_description(description, raw, platform):
    """Append sgcarmart's features and accessories to the description."""
    if platform == "sgcarmart":
        return " ".join(part for part in (
            description, raw.get("features"), raw.get("accessories")
        ) if part)
    return description

def _get_id(url) -> str:
    return hashlib.md5(url.strip().encode("utf-8")).hexdigest()[:16]

def _is_missing(text) -> bool:
    """
    returns True if (null, "N.A." or "")
    """
    return text is None or str(text).strip().lower() in ['', 'n.a.']

def _to_number(text) -> float | None:
    """Extract first number from scraped text
    '16,700km' -> 16700.0
    'S$179,988' -> 179988.0
    "108,000 km (10.9k /yr)" -> 108000.0
    Parethesis content is ignored (sgcarmart edge case)
    """
    if _is_missing(text):
        return None
    cleaned = re.sub(r'\([^)]*\)', '', str(text))  # drop e.g. '(10.9k /yr)'
    cleaned = re.sub(r'[^\d.]', '', cleaned)       # keep digits and dots only
    try:
        return float(cleaned)
    except ValueError:
        return None

def _normalize_fuel_type(value) -> str | None:
    """Normalize platform fuel values to 'Petrol', 'Diesel', 'Electric' or 'Hybrid'.
    carousell: {'propellant': 'Petrol-Electric'} -> 'Hybrid'
    sgcarmart: 'Diesel (Euro 5 Engine and Above)' -> 'Diesel'
    """
    if isinstance(value, dict):
        value = value.get("propellant")
    if _is_missing(value):
        return None
    fuel = str(value).lower()
    if "hybrid" in fuel or ("electric" in fuel and "petrol" in fuel) \
            or ("electric" in fuel and "diesel" in fuel):
        return "Hybrid"
    if "electric" in fuel:
        return "Electric"
    if "diesel" in fuel:
        return "Diesel"
    if "petrol" in fuel:
        return "Petrol"
    return None

def _parse_reg_date(raw) -> str | None:
    """Normalize reg_date
    '19-Aug-2024' -> '19 Aug 2024'
    '23 May 2017' -> '23 May 2017' (unchanged)
    """
    text = raw.get("reg_date")
    if _is_missing(text):
        return None
    for fmt in ('%d %b %Y', '%d-%b-%Y'):
        try:
            return datetime.strptime(str(text).strip(), fmt).strftime('%d %b %Y')
        except ValueError:
            continue
    return None

def _parse_coe_months(text) -> int | None:
    """Parse coe_left into total months remaining (days ignored).
    '7yrs 10mths 20days COE left' -> 94   (sgcarmart)
    '10yrs  COE left'             -> 120  (years only)
    '11mths 26days COE left'      -> 11   (no years)
    '3 years left'                -> 36   (carousell)
    None if missing or no year/month part found."""
    if _is_missing(text):
        return None
    months = 0
    found = False
    # regex obtains the numbers preceding 'y', 'm', 'd'
    for value, unit in re.findall(r'(\d+)\s*(yrs?|years?|mths?|months?|days?)',
                                  str(text).lower()):
        found = True
        if unit[0] == 'y':
            months += int(value) * 12
        elif unit[0] == 'm':
            months += int(value)
        # 'd' days ignored
    return months if found else None

def _write_json(record, path):
    """Write record to path as JSON without ever leaving a half-written file.
 
    Returns (True, "") on success, or (False, reason) on failure.
    """
    # Step 1: turn the data into bytes in memory first. If the data can't be
    # stored (a set, a datetime, a circular reference, odd characters) we find
    # out here, before the real file has been touched at all.
    try:
        payload = json.dumps(record, indent=4, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as e:
        return False, f"Data cannot be stored as JSON: {e}"
 
    # Step 2: write to a temporary file next to the real one, then swap it in.
    # os.replace is all-or-nothing, so a crash or Ctrl+C mid-write can't leave
    # the real file half-written.
    tmp_path = path + ".tmp"
    try:
        folder = os.path.dirname(path)
        if folder:  # a path like "data.json" has no folder part
            os.makedirs(folder, exist_ok=True)
        with open(tmp_path, "wb") as f:
            f.write(payload)
        os.replace(tmp_path, path)
        return True, ""
    except OSError as e:  # permission denied, disk full, path is a folder, ...
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        return False, f"Could not write {path}: {e}"

    