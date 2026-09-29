import json
import re
import os
import hashlib
from schemas import PLATFORM_FIELD_MAP

DATA_FILE = "data/output/results.json"
USER_INPUT_FILE = "data/output/user_input.json" #new
CAROUSELL_LISTINGS = "data/carousell_listings.json"
SGCARMART_LISTINGS = "data/sgcarmart_listings.json"
AGGREGATED_LISTINGS = "data/aggregated_listings.json"

def load(path=DATA_FILE):
    try:
        with open(path, 'r') as f:
            contents = json.load(f)
    except:
        contents = None
    return contents


def save(record, path=DATA_FILE):
    with open(path, 'w') as f:
        json.dump(record, f, indent=4)
    # TODO: Error Handling

def save_user_input(record, path=USER_INPUT_FILE):
    # Write the users answers to json file. Returns True if it worked, False if failed.
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(record, f, indent=4, ensure_ascii=False)
        return True
    except (OSError, TypeError):
        return False


def load_listings():
    listings = load(AGGREGATED_LISTINGS)
    if listings is None:
        carousell_listings = load(CAROUSELL_LISTINGS)
        sgcarmart_listings = load(SGCARMART_LISTINGS)
        carousell_listings = normalize_listings(carousell_listings, "carousell")
        sgcarmart_listings = normalize_listings(sgcarmart_listings, "sgcarmart")
        listings = carousell_listings + sgcarmart_listings
        save(listings, AGGREGATED_LISTINGS)
    
    return listings

def query(listings, filter_fn):
    raise NotImplementedError  # TODO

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
    # TODO: concatenate features and accessories into description
    # if the platform is sgcarmart
    listing = {key: raw.get(key) for key in [
        "make", "model", "transmission", "description", "url"
    ]}
    listing["platform"] = platform
    listing["id"] = _get_id(raw.get("url"))
    listing["title"] = raw.get(mapping["title"])
    listing["car_type"] = raw.get(mapping["car_type"]) if mapping["car_type"] else None
    listing["price"] = _to_number(raw.get(mapping["price"]))
    listing["mileage_km"] = _to_number(raw.get(mapping["mileage_km"]))                         
    listing["age_years"] = _parse_age_years(raw, platform)       
    listing["coe_left_months"] = _parse_coe_months(raw.get(mapping["coe_left_months"]))             
    listing["depreciation_yr"] = _to_number(raw.get(mapping["depreciation_yr"])) 
    listing["owners"] = _to_number(raw.get(mapping["owners"]))
    listing["fuel_type"] = raw.get(mapping["fuel_type"])

    return listing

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

def _parse_age_years(raw, platform):
    pass # TODO

def _parse_coe_months(text):
    pass # TODO