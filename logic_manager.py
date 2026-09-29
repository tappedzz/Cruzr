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

STRONG_MATCH_MIN = 85            # 85-100 Strong match
PARTIAL_MATCH_MIN = 65           # 65-84 Partial match, below 65 Weak match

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
    """Not asked yet by io_manager -> None until the question is added."""
    return user_input.get("max_mileage_km")


def preferred_fuel_type(user_input):
    """Not asked yet by io_manager -> None until the question is added."""
    fuel_type = user_input.get("fuel_type")
    return fuel_type.lower() if fuel_type else None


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


def evaluate(record, listings):
    raise NotImplementedError  # TODO


def score(record, listing):
    raise NotImplementedError  # TODO


def route(record, evaluation):
    raise NotImplementedError  # TODO
