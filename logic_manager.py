# might be helpful for business logic (verifying depreciation calculation given by sites)
# https://www.carzworld.com.sg/blogs/news/how-to-avoid-overpaying-for-a-used-car-in-singapore-2026-guide

from datetime import date, datetime
import schemas


# ---------------------------------------------------------------------------
# Rule settings
# ---------------------------------------------------------------------------

# User preference matching: score starts at 100, penalties are subtracted
BUDGET_FILTER_TOLERANCE_PCT = 25 # pre-API: drop listings more than this % over budget
BUDGET_TOLERANCE_PCT = 10        # more than 10% over budget -> reject
BUDGET_PENALTY_PER_PCT = 2.5     # 5% over -> 12.5, 10% over -> 25
BUDGET_MAX_PENALTY = 25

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
SEATS_PENALTY = 20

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

UNVERIFIED_LIMIT = 2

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

CONFIDENCE_WEIGHTS = {
    "accident_history": 15, "service_records": 15, "coe_left_months": 10,
    "mileage_km": 10, "reg_date": 5, "owners": 10,
    "price": 5, "transmission": 5, "fuel_type": 5,
    "seats": 10, "car_type": 10,
}

CONFIDENCE_HIGH_MIN = 70
CONFIDENCE_MEDIUM_MIN = 50        # below this is Low

RANK_MATCH_WEIGHT = 0.6
RANK_RISK_WEIGHT = 0.4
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
    if not limit:
        return 0
    return max((value - limit) / limit * 100, 0)

def check_hard_constraints(record, user_input):
    """No hard rejects for now. Budget is a graded range."""
    return []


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

def filter_over_budget(listings, budget):
    """Drop listings priced more than BUDGET_FILTER_TOLERANCE_PCT above the
    user's budget. Listings with an unknown price are kept."""
    if not budget:
        return listings
    limit = budget * (100 + BUDGET_FILTER_TOLERANCE_PCT) / 100
    return [l for l in listings if l.get("price") is None or l.get("price") <= limit]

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
    label = "Above budget" if over <= BUDGET_TOLERANCE_PCT else "Well above budget"
    return (penalty, f"{label} by {over:.1f}% (S${price - budget:,.0f})", None)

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

def penalty_seats(record, user_input):
    wanted = preferred_seats(user_input)
    if wanted is None:
        return NO_PENALTY
    seats = record.get("seats")
    if seats is None:
        return (0, None, "seats")
    if seats < wanted:
        return (SEATS_PENALTY, f"Only {seats} seats, you need {wanted}", None)
    return NO_PENALTY

SOFT_CHECKS = [
    penalty_budget, penalty_coe, penalty_mileage, penalty_year,
    penalty_transmission, penalty_car_type, penalty_fuel_type,
    penalty_brand, penalty_seats,
]

def match_band(match_score, unverified=0):
    if match_score >= STRONG_MATCH_MIN:
        return "Partial match" if unverified >= UNVERIFIED_LIMIT else "Strong match"
    if match_score >= PARTIAL_MATCH_MIN:
        return "Partial match"
    return "Weak match"

def calculate_confidence(record):
    """Return (confidence_score, breakdown)."""
    total = 0
    breakdown = []

    for field, weight in CONFIDENCE_WEIGHTS.items():
        value = listing_owners(record) if field == "owners" else record.get(field)
        verified = value is not None

        if verified:
            total += weight

        breakdown.append({
            "field": field,
            "weight": weight,
            "verified": verified,
        })

    return total, breakdown

def confidence_band(confidence):
    if confidence >= CONFIDENCE_HIGH_MIN:
        return "High"
    if confidence >= CONFIDENCE_MEDIUM_MIN:
        return "Medium"
    return "Low"

def rank_score(match_score, risk_score, confidence):
    match_contribution = RANK_MATCH_WEIGHT * match_score
    risk_contribution = RANK_RISK_WEIGHT * (100 - risk_score)
    confidence_multiplier = 0.5 + 0.5 * confidence / 100

    base = match_contribution + risk_contribution
    final_score = round(base * confidence_multiplier, 1)

    breakdown = {
        "match_contribution": round(match_contribution, 1),
        "risk_contribution": round(risk_contribution, 1),
        "base_score": round(base, 1),
        "confidence_multiplier": round(confidence_multiplier, 3),
        "final_score": final_score,
    }

    return final_score, breakdown

FLAG_TAGS = {
    "Transmission": "Transmission mismatch", "Fuel type": "Fuel type mismatch",
    "Car type": "Car type mismatch", "Brand": "Brand mismatch",
    "COE": "Short COE", "Only": "Too few seats",
}

def build_warnings(record, user_input, match, risk_reasons, confidence):
    warnings = []
    over = percent_over(record.get("price") or 0, user_input.get("budget") or 0)
    if over > BUDGET_TOLERANCE_PCT:
        warnings.append("Well above budget")
    elif over > 0:
        warnings.append("Above budget")
    max_km = preferred_max_mileage(user_input)
    if max_km and percent_over(record.get("mileage_km") or 0, max_km) > 0:
        warnings.append("Mileage above your maximum")
    min_year, reg_year = preferred_min_year(user_input), listing_reg_year(record)
    if min_year and reg_year and reg_year < min_year:
        warnings.append("Below minimum manufacturing year")
    for flag in match["match_flags"]:
        for prefix, tag in FLAG_TAGS.items():
            if flag.startswith(prefix):
                warnings.append(tag)
    warnings.extend(risk_reasons)
    if confidence < CONFIDENCE_MEDIUM_MIN:
        warnings.append("Low confidence: key data missing")
    return warnings

def merge_assessment(listing, assessment):
    """Fill gaps from the AI assessment without overwriting real scraped data."""
    record = dict(listing)
    for key, value in (assessment or {}).items():
        if key != "id" and record.get(key) is None:
            record[key] = value
    return record

def match_preferences(record, user_input):
    total_penalty = 0
    flags = []
    unknown_fields = []
    breakdown = []

    for check in SOFT_CHECKS:
        penalty, flag, unknown = check(record, user_input)

        total_penalty += penalty

        if flag:
            flags.append(flag)

        if unknown:
            unknown_fields.append(unknown)

        breakdown.append({
            "factor": check.__name__.replace("penalty_", "").replace("_", " ").title(),
            "penalty": penalty,
            "flag": flag,
            "unknown": unknown,
        })

    reject_reasons = check_hard_constraints(record, user_input)
    match_score = round(max(100.0 - total_penalty, 0.0), 1)

    return {
        "rejected": len(reject_reasons) > 0,
        "reject_reasons": reject_reasons,
        "match_score": match_score,
        "match_band": match_band(match_score),
        "match_flags": flags,
        "unknown_fields": unknown_fields,
        "match_breakdown": breakdown,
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
    """Return (risk_score, reasons, breakdown)."""
    risk = 0
    reasons = []
    breakdown = []

    if record.get("accident_history") is True:
        risk += ACCIDENT_RISK
        reason = f"Accident history (+{ACCIDENT_RISK})"
        reasons.append(reason)
        breakdown.append({
            "factor": "Accident history",
            "points": ACCIDENT_RISK,
            "reason": reason,
        })
    else:
        breakdown.append({
            "factor": "Accident history",
            "points": 0,
            "reason": "No confirmed accident history",
        })

    if record.get("service_records") == "none":
        risk += NO_SERVICE_RECORD_RISK
        reason = f"No servicing records (+{NO_SERVICE_RECORD_RISK})"
        reasons.append(reason)
        breakdown.append({
            "factor": "Service records",
            "points": NO_SERVICE_RECORD_RISK,
            "reason": reason,
        })
    else:
        breakdown.append({
            "factor": "Service records",
            "points": 0,
            "reason": "No risk added from service records",
        })

    yearly_km = km_per_year(record, today)

    if yearly_km is not None and yearly_km > HIGH_MILEAGE_KM_PER_YEAR:
        risk += HIGH_MILEAGE_RISK
        reason = (
            f"Very high mileage, about "
            f"{yearly_km:,.0f} km per year (+{HIGH_MILEAGE_RISK})"
        )
        reasons.append(reason)
        breakdown.append({
            "factor": "Mileage",
            "points": HIGH_MILEAGE_RISK,
            "reason": reason,
        })
    else:
        if yearly_km is None:
            mileage_reason = "Mileage/year could not be verified"
        else:
            mileage_reason = f"About {yearly_km:,.0f} km/year"

        breakdown.append({
            "factor": "Mileage",
            "points": 0,
            "reason": mileage_reason,
        })

    owners = listing_owners(record)

    if owners is not None and owners >= MULTIPLE_OWNERS_MIN:
        risk += MULTIPLE_OWNERS_RISK
        reason = f"{owners} previous owners (+{MULTIPLE_OWNERS_RISK})"
        reasons.append(reason)
        breakdown.append({
            "factor": "Previous owners",
            "points": MULTIPLE_OWNERS_RISK,
            "reason": reason,
        })
    else:
        breakdown.append({
            "factor": "Previous owners",
            "points": 0,
            "reason": (
                f"{owners} previous owner(s)"
                if owners is not None
                else "Owner count unknown"
            ),
        })

    issue_points, issue_reasons = other_issues_risk(record)

    risk += issue_points
    reasons.extend(issue_reasons)

    issues = dict.fromkeys(record.get("other_issues") or [])

    if issues:
        for issue in issues:
            if issue in ISSUE_RISK:
                breakdown.append({
                    "factor": ISSUE_LABELS[issue],
                    "points": ISSUE_RISK[issue],
                    "reason": ISSUE_LABELS[issue],
                })
    else:
        breakdown.append({
            "factor": "Other issues",
            "points": 0,
            "reason": "No reported issues",
        })

    return min(risk, MAX_RISK), reasons, breakdown

def classify_risk(risk_score):
    if risk_score <= LOW_RISK_MAX:
        return "Low"
    if risk_score <= MEDIUM_RISK_MAX:
        return "Medium"
    return "High"

# ---------------------------------------------------------------------------
# Insurance Recommendation Logic
# ---------------------------------------------------------------------------

def recommend_insurance(car, today=None):
    """
    Recommend motor insurance coverage based on car listing details.
    """
    if today is None:
        today = datetime.today().date()

    price = car.get("price")
    coe_left = car.get("coe_left_months")
    reg_date = car.get("reg_date")

    age_years = None

    if reg_date:
        for fmt in ("%d %b %Y", "%b %Y", "%Y-%m"):
            try:
                registered = datetime.strptime(reg_date, fmt).date()
                age_years = (
                    today.year - registered.year
                    - ((today.month, today.day)
                       < (registered.month, registered.day))
                )
                break
            except ValueError:
                continue

    # Missing information: avoid making a strong recommendation.
    if price is None or coe_left is None:
        return {
            "recommended_coverage": None,
            "reason": [
                "Insufficient car information to make a useful "
                "coverage recommendation."
            ],
            "alternatives": [
                "comprehensive",
                "third_party_fire_theft",
                "third_party_only",
            ],
            "premium_estimate_sgd": None,
            "premium_status": "quote_required",
        }

    # Starting heuristics; adjust after evaluating sample listings.
    if price >= 80000:
        coverage = "comprehensive"
        reason = (
            "Consider comprehensive coverage because the car's "
            "listed price is relatively high."
        )
        alternatives = [
            "third_party_fire_theft",
            "third_party_only",
        ]

    elif price <= 20000 and coe_left <= 24:
        coverage = "third_party_only"
        reason = (
            "Limited coverage may be worth considering because "
            "the car has a relatively low listed price and little "
            "COE remaining. You would bear the cost of damage "
            "to your own car."
        )
        alternatives = [
            "third_party_fire_theft",
            "comprehensive",
        ]

    else:
        coverage = "third_party_fire_theft"
        reason = (
            "Consider TPFT as a middle-ground option. Compare "
            "its quote and policy benefits against comprehensive "
            "coverage before deciding."
        )
        alternatives = [
            "comprehensive",
            "third_party_only",
        ]

    return {
        "recommended_coverage": coverage,
        "reason": [reason],
        "alternatives": alternatives,
        "premium_estimate_sgd": None,
        "premium_status": "quote_required",
    }

# ---------------------------------------------------------------------------
# Pipeline functions called by main.py
# ---------------------------------------------------------------------------

def route(evaluation):
    """Outcome path for an evaluated listing: 'Rejected' or its match band."""
    if evaluation["rejected"]:
        return "Rejected"
    return evaluation["match_band"]

def evaluate(record, user_input, today=None):
    match = match_preferences(record, user_input)

    risk_score, risk_reasons, risk_breakdown = calculate_risk(record, today)
    confidence, confidence_breakdown = calculate_confidence(record)

    band = confidence_band(confidence)
    risk_category = classify_risk(risk_score)

    rank, rank_breakdown = rank_score(
        match["match_score"],
        risk_score,
        confidence
    )

    evaluation = {
        "platform": record.get("platform"),
        "id": record.get("id"),
        "title": record.get("title"),
        "url": record.get("url"),
        "price": record.get("price"),

        **match,

        "risk_score": risk_score,
        "risk_category": risk_category,
        "risk_reasons": risk_reasons,
        "risk_breakdown": risk_breakdown,

        "confidence": confidence,
        "confidence_band": band,
        "confidence_breakdown": confidence_breakdown,

        "risk_label": f"{risk_category} risk, {band.lower()} confidence",

        "warnings": build_warnings(
            record,
            user_input,
            match,
            risk_reasons,
            confidence
        ),

        "rank_score": rank,
        "rank_breakdown": rank_breakdown,
    }
    evaluation["route"] = route(evaluation)
    return evaluation


def evaluate_recommendations(ai_response, listings, user_input, today=None):
    by_id = {listing["id"]: listing for listing in listings}
    results = []

    for item in ai_response.get("recommended", []):
        listing = by_id.get(item["id"])

        if listing is None:
            continue

        enriched_listing = merge_assessment(listing, item)

        evaluation = evaluate(
            enriched_listing,
            user_input,
            today
        )
        
        evaluation["insurance"] = recommend_insurance(
            enriched_listing,
            today=today,
        )

        evaluation["listing"] = dict(enriched_listing)
        evaluation["ai_reason"] = item["reason"]

        results.append(evaluation)

    results.sort(
        key=lambda e: (e["rejected"], -e["rank_score"])
    )

    for rank, result in enumerate(results, 1):
        result["rank"] = rank

    return results