# might be helpful for business logic (verifying depreciation calculation given by sites)
# https://www.carzworld.com.sg/blogs/news/how-to-avoid-overpaying-for-a-used-car-in-singapore-2026-guide

from datetime import date, datetime
import schemas

# ---------------------------------------------------------------------------
# Rule settings
# ---------------------------------------------------------------------------

# User preference matching: score starts at 100, penalties are subtracted
BUDGET_TOLERANCE_PCT = 10        # more than 10% over budget -> reject
BUDGET_PENALTY_PER_PCT = 2.5     # 5% over -> 12.5, 10% over -> 25
BUDGET_MAX_PENALTY = 25

COE_REJECT_FRACTION = 0.5        # COE left below half the minimum -> reject
COE_PENALTY_PER_YEAR = 4
COE_MAX_PENALTY = 20

MILEAGE_PENALTY_PER_PCT = 0.5    # 10% over max -> 5, 30%+ over -> 15
MILEAGE_MAX_PENALTY = 15

YEAR_PENALTY_PER_YEAR = 3
YEAR_MAX_PENALTY = 10

TRANSMISSION_PENALTY = 10
CAR_TYPE_PENALTY = 10
FUEL_TYPE_PENALTY = 5
BRAND_PENALTY = 5

STRONG_MATCH_MIN = 91            # 91-100 Strong match (everything fits or one small miss)
PARTIAL_MATCH_MIN = 65           # 65-90 Partial match (one big miss), below 65 Weak match

# Risk scoring
ACCIDENT_RISK = 30
NO_SERVICE_RECORD_RISK = 15
HIGH_MILEAGE_RISK = 20
HIGH_MILEAGE_KM_PER_YEAR = 20_000
MULTIPLE_OWNERS_RISK = 10
MULTIPLE_OWNERS_MIN = 3
OTHER_ISSUES_MAX_RISK = 30
MAX_RISK = 100

LOW_RISK_MAX = 29                # 0-29 Low, 30-59 Medium, 60-100 High
MEDIUM_RISK_MAX = 59

# Risk points for each issue the AI can report (keys from schemas.OTHER_ISSUE_TYPES)
ISSUE_RISK = {
    "flood_damage": 20,
    "engine_gearbox": 20,
    "warning_lights": 10,
    "overheating": 10,
    "rust_body_damage": 10,
    "ageing_battery": 10,
    "ex_phv_taxi": 10,
    "heavy_modifications": 10,
    "tyres": 5,
    "aircon": 5,
}

# How each issue is shown to the user
ISSUE_LABELS = {
    "flood_damage": "Flood damage",
    "engine_gearbox": "Engine/gearbox problem",
    "warning_lights": "Warning lights on",
    "overheating": "Overheating/cooling issues",
    "rust_body_damage": "Rust or body damage",
    "ageing_battery": "Ageing hybrid/EV battery",
    "ex_phv_taxi": "Ex-private hire/taxi",
    "heavy_modifications": "Heavy modifications",
    "tyres": "Tyres need changing",
    "aircon": "Aircon not cold",
}

CONFIDENCE_FIELDS = [
    "price", "mileage_km", "reg_date", "coe_left_months",
    "transmission", "fuel_type", "car_type", "owners",
    "seats", "accident_history", "service_records"]

# What each multiple-choice answer (A/B/C) means as a value
SEATS_BY_CHOICE = {"A": 5, "B": 7, "C": 8}
MIN_COE_YEARS_BY_CHOICE = {"A": 7, "B": 4, "C": None}        # None = no minimum
MIN_YEAR_BY_CHOICE = {"A": 2022, "B": 2018, "C": None}
TRANSMISSION_BY_CHOICE = {"A": "auto", "B": "manual", "C": None}

REG_DATE_FORMAT = "%d %b %Y"     # '28 Jul 2020', as normalized by data_manager


# ---------------------------------------------------------------------------
# User preference helpers: turn user_input answers into values.
# Every helper returns None when the user has no preference.
# ---------------------------------------------------------------------------

def _answer_value(user_input, field, value_by_choice):
    """Look up the value behind a multiple-choice answer.
    io_manager stores the option text (e.g. 'Mid-size (7-seater)'), so find
    which letter that text belongs to in USER_INPUT_SCHEMA."""
    answer = user_input.get(field)
    choices = schemas.USER_INPUT_SCHEMA[field]["choices"]
    for letter, text in choices.items():
        if text == answer:
            return value_by_choice.get(letter)
    return None


def preferred_seats(user_input):
    return _answer_value(user_input, "seater", SEATS_BY_CHOICE)


def preferred_min_coe_years(user_input):
    return _answer_value(user_input, "coe", MIN_COE_YEARS_BY_CHOICE)


def preferred_min_year(user_input):
    return _answer_value(user_input, "manufacturing_year", MIN_YEAR_BY_CHOICE)


def preferred_transmission(user_input):
    return _answer_value(user_input, "transmission", TRANSMISSION_BY_CHOICE)

def preferred_car_types(user_input):
    """List of lowercase car types, e.g. ['suv', 'mpv']."""
    car_types = user_input.get("car_type")
    return car_types if car_types else None


def preferred_max_mileage(user_input):
    return user_input.get("max_mileage") or None   # 0 or missing -> no limit

def percent_over(value, limit):
    if not limit:
        return 0
    return max((value - limit) / limit * 100, 0)


def preferred_fuel_type(user_input):
    fuel_type = user_input.get("fuel_type")
    if not fuel_type or "no preference" in fuel_type.lower():
        return None
    return fuel_type.lower()

def preferred_brand(user_input):
    """Not asked yet by io_manager -> None until the question is added."""
    brand = user_input.get("brand")
    return brand.lower() if brand else None


# ---------------------------------------------------------------------------
# Listing helpers: read a field from the AI-enriched listing.
# Every helper returns None when the listing does not state it.
# ---------------------------------------------------------------------------

def _reg_date(record):
    try:
        return datetime.strptime(record.get("reg_date"), REG_DATE_FORMAT).date()
    except (TypeError, ValueError):
        return None


def listing_reg_year(record):
    """Registration year, used as the manufacturing year."""
    reg_date = _reg_date(record)
    return reg_date.year if reg_date else None


def listing_age_years(record, today=None):
    """Years since registration. `today` can be fixed for repeatable tests."""
    reg_date = _reg_date(record)
    if reg_date is None:
        return None
    today = today or date.today()
    return max((today - reg_date).days / 365.25, 0)


def listing_coe_years(record):
    months = record.get("coe_left_months")
    return months / 12 if months is not None else None


def listing_transmission(record):
    """'Auto' / 'Automatic' -> 'auto', 'Manual' -> 'manual'."""
    transmission = record.get("transmission")
    if not isinstance(transmission, str):
        return None
    transmission = transmission.lower()
    if "auto" in transmission:
        return "auto"
    if "manual" in transmission:
        return "manual"
    return None


def listing_fuel_type(record):
    """Carousell currently gives the whole specifications dict, so read
    'propellant' from it. Returns e.g. 'petrol' or 'petrol-electric'."""
    fuel_type = record.get("fuel_type")
    if isinstance(fuel_type, dict):
        fuel_type = fuel_type.get("propellant")
    return fuel_type.lower() if isinstance(fuel_type, str) else None


def listing_owners(record):
    """Scraped owner count first, AI-extracted count as a fallback."""
    owners = record.get("owners")
    if owners is None:
        owners = record.get("num_owners")
    return int(owners) if owners is not None else None


def listing_brand(record):
    make = record.get("make")
    return make.lower() if isinstance(make, str) else None


# ---------------------------------------------------------------------------
# Hard constraints: mismatches that make a car useless to the user.
# Each check returns a reject reason, or None if the listing passes or the
# data needed is missing (missing data is never a reason to reject).
# ---------------------------------------------------------------------------

def percent_over(value, limit):
    """How far value is above limit, in percent (0 if not above)."""
    return max((value - limit) / limit * 100, 0)


def check_budget_reject(record, user_input):
    price = record.get("price")
    budget = user_input.get("budget")
    if price is None or not budget:
        return None
    over = percent_over(price, budget)
    if over > BUDGET_TOLERANCE_PCT:
        return f"{over:.0f}% over budget (S${price:,.0f} vs S${budget:,.0f})"
    return None


def check_seats_reject(record, user_input):
    wanted = preferred_seats(user_input)
    seats = record.get("seats")
    if wanted is None or seats is None:
        return None
    if seats < wanted:
        return f"Only {seats} seats, you need {wanted}"
    return None


def check_coe_reject(record, user_input):
    min_years = preferred_min_coe_years(user_input)
    coe_years = listing_coe_years(record)
    if min_years is None or coe_years is None:
        return None
    if coe_years < min_years * COE_REJECT_FRACTION:
        return f"Only {coe_years:.1f} years of COE left, less than half of your {min_years}-year minimum"
    return None


def check_hard_constraints(record, user_input):
    """List of reasons to reject the listing. Empty list = not rejected."""
    checks = [check_budget_reject, check_seats_reject, check_coe_reject]
    reasons = []
    for check in checks:
        reason = check(record, user_input)
        if reason:
            reasons.append(reason)
    return reasons


# ---------------------------------------------------------------------------
# Soft penalties: each check returns (penalty, flag, unknown_field)
#   no preference or listing matches -> (0, None, None)
#   listing is missing the data      -> (0, None, "<field>")  never penalised
#   listing does not match           -> (points, "<why>", None)
# ---------------------------------------------------------------------------

NO_PENALTY = (0, None, None)


def fuel_category(fuel_type):
    """Group fuel descriptions: 'petrol-electric' -> 'hybrid', 'Petrol' -> 'petrol'."""
    if not fuel_type:
        return None
    fuel_type = fuel_type.lower()
    is_electric = "electric" in fuel_type
    if "hybrid" in fuel_type or (is_electric and ("petrol" in fuel_type or "diesel" in fuel_type)):
        return "hybrid"
    if is_electric:
        return "electric"
    if "diesel" in fuel_type:
        return "diesel"
    if "petrol" in fuel_type:
        return "petrol"
    return fuel_type


def penalty_budget(record, user_input):
    price = record.get("price")
    budget = user_input.get("budget")
    if not budget:
        return NO_PENALTY
    if price is None:
        return (0, None, "price")
    over = percent_over(price, budget)
    if over == 0:
        return NO_PENALTY
    penalty = min(over * BUDGET_PENALTY_PER_PCT, BUDGET_MAX_PENALTY)
    return (penalty, f"Above budget by {over:.1f}% (S${price - budget:,.0f})", None)


def penalty_coe(record, user_input):
    min_years = preferred_min_coe_years(user_input)
    if min_years is None:
        return NO_PENALTY
    coe_years = listing_coe_years(record)
    if coe_years is None:
        return (0, None, "COE left")
    short = min_years - coe_years
    if short <= 0:
        return NO_PENALTY
    penalty = min(short * COE_PENALTY_PER_YEAR, COE_MAX_PENALTY)
    return (penalty, f"COE {short:.1f} years short of your {min_years}-year minimum", None)


def penalty_mileage(record, user_input):
    max_mileage = preferred_max_mileage(user_input)
    if max_mileage is None:
        return NO_PENALTY
    mileage = record.get("mileage_km")
    if mileage is None:
        return (0, None, "mileage")
    over = percent_over(mileage, max_mileage)
    if over == 0:
        return NO_PENALTY
    penalty = min(over * MILEAGE_PENALTY_PER_PCT, MILEAGE_MAX_PENALTY)
    return (penalty, f"Mileage {mileage:,.0f} km is {over:.0f}% above your {max_mileage:,.0f} km maximum", None)


def penalty_year(record, user_input):
    min_year = preferred_min_year(user_input)
    if min_year is None:
        return NO_PENALTY
    reg_year = listing_reg_year(record)
    if reg_year is None:
        return (0, None, "registration year")
    years_older = min_year - reg_year
    if years_older <= 0:
        return NO_PENALTY
    penalty = min(years_older * YEAR_PENALTY_PER_YEAR, YEAR_MAX_PENALTY)
    return (penalty, f"Registered {reg_year}, {years_older} years older than your {min_year} minimum", None)


def penalty_transmission(record, user_input):
    wanted = preferred_transmission(user_input)
    if wanted is None:
        return NO_PENALTY
    transmission = listing_transmission(record)
    if transmission is None:
        return (0, None, "transmission")
    if transmission != wanted:
        return (TRANSMISSION_PENALTY, f"Transmission is {transmission}, you prefer {wanted}", None)
    return NO_PENALTY

def _squash(text):
    return text.lower().replace(" ", "").replace("-", "")

def penalty_car_type(record, user_input):
    wanted = preferred_car_types(user_input)
    if wanted is None:
        return NO_PENALTY
    car_type = record.get("car_type")
    if not isinstance(car_type, str):
        return (0, None, "car type")
    car_type = car_type.lower()
    # 'in' so that sgcarmart types like 'Luxury Sedan' still match 'sedan'
    if not any(_squash(w) in _squash(car_type) for w in wanted):
        return (CAR_TYPE_PENALTY, f"Car type is {car_type}, you want {', '.join(wanted)}", None)
    return NO_PENALTY


def penalty_fuel_type(record, user_input):
    wanted = fuel_category(preferred_fuel_type(user_input))
    if wanted is None:
        return NO_PENALTY
    fuel_type = fuel_category(listing_fuel_type(record))
    if fuel_type is None:
        return (0, None, "fuel type")
    if fuel_type != wanted:
        return (FUEL_TYPE_PENALTY, f"Fuel type is {fuel_type}, you prefer {wanted}", None)
    return NO_PENALTY


def penalty_brand(record, user_input):
    wanted = preferred_brand(user_input)
    if wanted is None:
        return NO_PENALTY
    brand = listing_brand(record)
    if brand is None:
        return (0, None, "brand")
    make_and_model = f"{brand} {record.get('model') or ''}".lower()
    # matches 'toyota' and 'toyota sienta' for a Toyota Sienta
    if wanted not in make_and_model and brand not in wanted:
        return (BRAND_PENALTY, f"Brand is {brand}, you prefer {wanted}", None)
    return NO_PENALTY


SOFT_CHECKS = [
    penalty_budget, penalty_coe, penalty_mileage, penalty_year,
    penalty_transmission, penalty_car_type, penalty_fuel_type, penalty_brand,
]


def match_band(match_score):
    if match_score >= STRONG_MATCH_MIN:
        return "Strong match"
    if match_score >= PARTIAL_MATCH_MIN:
        return "Partial match"
    return "Weak match"

def calculate_confidence(record):
    """% of the key fields the rules need that the listing actually states."""
    known = 0
    for field in CONFIDENCE_FIELDS:
        value = listing_owners(record) if field == "owners" else record.get(field)
        if value is not None:
            known += 1
    return round(100 * known / len(CONFIDENCE_FIELDS))


def merge_assessment(listing, assessment):
    """Fill gaps from the AI assessment without overwriting real scraped data."""
    record = dict(listing)
    for key, value in (assessment or {}).items():
        if key != "id" and record.get(key) is None:
            record[key] = value
    return record

def match_preferences(record, user_input):
    """Run the hard constraints and soft penalties for one listing.
    The score starts at 100 and each mismatch subtracts its penalty."""
    total_penalty = 0
    flags = []
    unknown_fields = []
    for check in SOFT_CHECKS:
        penalty, flag, unknown = check(record, user_input)
        total_penalty += penalty
        if flag:
            flags.append(flag)
        if unknown:
            unknown_fields.append(unknown)

    reject_reasons = check_hard_constraints(record, user_input)
    if preferred_seats(user_input) is not None and record.get("seats") is None:
        unknown_fields.append("seats")
    match_score = round(max(100.0 - total_penalty, 0.0), 1)
    return {
        "rejected": len(reject_reasons) > 0,
        "reject_reasons": reject_reasons,
        "match_score": match_score,
        "match_band": match_band(match_score),
        "match_flags": flags,
        "unknown_fields": unknown_fields,
        "confidence": calculate_confidence(record),
    }


# ---------------------------------------------------------------------------
# Risk scoring: points are only added when the issue is confirmed.
# Unknown (None) never adds risk, it lowers the confidence score instead.
# ---------------------------------------------------------------------------

def km_per_year(record, today=None):
    """Average km driven per year. Cars under a year old count as 1 year,
    so a nearly new car with a few thousand km is not flagged."""
    mileage = record.get("mileage_km")
    age = listing_age_years(record, today)
    if mileage is None or age is None:
        return None
    return mileage / max(age, 1)


def other_issues_risk(record):
    """Points for the extra issues the AI found, capped at OTHER_ISSUES_MAX_RISK.
    Returns (points, reasons). Unknown issue names are ignored."""
    points = 0
    reasons = []
    for issue in dict.fromkeys(record.get("other_issues") or []):  # drop repeats
        if issue in ISSUE_RISK:
            points += ISSUE_RISK[issue]
            reasons.append(f"{ISSUE_LABELS[issue]} (+{ISSUE_RISK[issue]})")
    if points > OTHER_ISSUES_MAX_RISK:
        reasons.append(f"Other issues capped at +{OTHER_ISSUES_MAX_RISK}")
        points = OTHER_ISSUES_MAX_RISK
    return points, reasons


def calculate_risk(record, today=None):
    """Add up the risk points for one listing. Returns (risk_score, reasons)."""
    risk = 0
    reasons = []

    if record.get("accident_history") is True:
        risk += ACCIDENT_RISK
        reasons.append(f"Accident history (+{ACCIDENT_RISK})")

    if record.get("service_records") == "none":
        risk += NO_SERVICE_RECORD_RISK
        reasons.append(f"No servicing records (+{NO_SERVICE_RECORD_RISK})")

    yearly_km = km_per_year(record, today)
    if yearly_km is not None and yearly_km > HIGH_MILEAGE_KM_PER_YEAR:
        risk += HIGH_MILEAGE_RISK
        reasons.append(f"Very high mileage, about {yearly_km:,.0f} km per year (+{HIGH_MILEAGE_RISK})")

    owners = listing_owners(record)
    if owners is not None and owners >= MULTIPLE_OWNERS_MIN:
        risk += MULTIPLE_OWNERS_RISK
        reasons.append(f"{owners} previous owners (+{MULTIPLE_OWNERS_RISK})")

    issue_points, issue_reasons = other_issues_risk(record)
    risk += issue_points
    reasons.extend(issue_reasons)

    return min(risk, MAX_RISK), reasons


def classify_risk(risk_score):
    if risk_score <= LOW_RISK_MAX:
        return "Low"
    if risk_score <= MEDIUM_RISK_MAX:
        return "Medium"
    return "High"


# ---------------------------------------------------------------------------
# Pipeline functions called by main.py
# ---------------------------------------------------------------------------

def score(record, user_input):
    """Match score (0-100) of one AI-enriched listing, used for ranking."""
    return match_preferences(record, user_input)["match_score"]


def route(evaluation):
    """Outcome path for an evaluated listing: 'Rejected' or its match band."""
    if evaluation["rejected"]:
        return "Rejected"
    return evaluation["match_band"]


def evaluate(record, user_input, today=None):
    """Run all business rules on one AI-enriched listing and return the
    decision dict that data_manager saves and io_manager displays.
    `today` can be fixed for repeatable tests."""
    match = match_preferences(record, user_input)
    risk_score, risk_reasons = calculate_risk(record, today)

    evaluation = {
        "platform": record.get("platform"),
        "id": record.get("id"),
        "title": record.get("title"),
        "url": record.get("url"),
        "price": record.get("price"),
        **match,
        "risk_score": risk_score,
        "risk_category": classify_risk(risk_score),
        "risk_reasons": risk_reasons,
    }
    evaluation["route"] = route(evaluation)
    return evaluation

def evaluate_recommendations(ai_response, listings, user_input, today=None):
    by_id = {listing["id"]: listing for listing in listings}
    results = []
    for item in ai_response.get("recommended", []):
        listing = by_id.get(item["id"])
        if listing is None:
            continue  # AI returned an id that isn't in the listings
        evaluation = evaluate(dict(listing), user_input, today)
        evaluation["ai_reason"] = item["reason"]
        results.append(evaluation)

        results.sort(key=lambda e: (e["rejected"],
                                -(e["match_score"] * e["confidence"] / 100),
                                e["risk_score"]))
    return results