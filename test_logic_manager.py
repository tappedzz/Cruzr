"""Tests for logic_manager's preference matching and risk scoring, using
hardcoded AI-enriched listings. No API or scraped data needed.

Run:        python test_logic_manager.py
In Docker:  docker run --rm <image> python test_logic_manager.py
No output means every test passed; a failing test raises AssertionError.
"""
import json
from datetime import date

import logic_manager as logic

TODAY = date(2026, 10, 10)  # fixed so age-based rules give the same result every run

# Answers as io_manager returns them (choice keys from USER_INPUT_SCHEMA).
# S$80k budget, SUV/MPV, 5 seats, automatic, 2018 or newer, 4+ years COE,
# at most 100,000 km, petrol, any brand
USER_INPUT = {
    "car_type": "suv, mpv",
    "budget": 80_000.0,
    "fuel_economy": "A",
    "seater": "A",
    "transmission": "A",
    "manufacturing_year": "B",
    "coe": "B",
    "max_mileage": 100_000,
    "fuel_type": "A",
    "brand": "",
    "preferences": "",
}

# Based on a real Carousell listing (Honda Vezel), normalized by data_manager,
# plus the fields the AI adds. Matches every preference; its only risk is age.
GOOD_LISTING = {
    "platform": "carousell", "id": "9db899f2e6860214",
    "title": "Honda Vezel 1.5 X (A)", "url": "https://www.carousell.sg/p/-1455380493",
    "make": "Honda", "model": "Vezel", "price": 67_800.0, "mileage_km": 60_000.0,
    "reg_date": "28 Jul 2020", "coe_left_months": 60, "transmission": "Auto",
    "fuel_type": {"propellant": "Petrol"}, "owners": 1,
    # from the AI
    "accident_history": False, "service_records": "full", "num_owners": None,
    "car_type": "suv", "seats": 5,
}


def listing(**changes):
    """GOOD_LISTING with some fields changed."""
    return {**GOOD_LISTING, **changes}


def user(**changes):
    """USER_INPUT with some answers changed."""
    return {**USER_INPUT, **changes}


# ---------------------------------------------------------------------------
# Preference helpers
# ---------------------------------------------------------------------------

def test_preference_helpers():
    assert logic.preferred_seats(USER_INPUT) == 5
    assert logic.preferred_seats(user(seater="B")) == 7
    assert logic.preferred_seats(user(seater="D")) is None
    assert logic.preferred_min_coe_years(USER_INPUT) == 4
    assert logic.preferred_min_coe_years(user(coe="C")) is None
    assert logic.preferred_min_year(USER_INPUT) == 2018
    assert logic.preferred_min_year(user(manufacturing_year="C")) is None
    assert logic.preferred_transmission(user(transmission="B")) == "manual"
    assert logic.preferred_transmission(user(transmission="C")) is None
    assert logic.preferred_car_types(USER_INPUT) == ["suv", "mpv"]
    assert logic.preferred_car_types(user(car_type="1, 5")) == ["sedan", "suv"]  # menu numbers
    assert logic.preferred_car_types(user(car_type="")) is None
    assert logic.preferred_max_mileage(user(max_mileage=0)) is None  # 0 means no limit
    assert logic.preferred_fuel_type(USER_INPUT) == "petrol"
    assert logic.preferred_brand(USER_INPUT) is None
    assert logic.preferred_brand(user(brand="Toyota")) == "toyota"


def test_fuel_category():
    assert logic.fuel_category("Petrol-Electric") == "hybrid"
    assert logic.fuel_category("Hybrid") == "hybrid"
    assert logic.fuel_category("Electric") == "electric"
    assert logic.fuel_category("Diesel") == "diesel"
    assert logic.fuel_category("Petrol") == "petrol"
    assert logic.fuel_category(None) is None


# ---------------------------------------------------------------------------
# Preference penalties and match score
# ---------------------------------------------------------------------------

def test_filter_over_budget():
    listings = [listing(price=100_000.0), listing(price=100_001.0), listing(price=None)]
    kept = logic.filter_over_budget(listings, 80_000.0)  # limit is 125% = 100,000
    assert [l["price"] for l in kept] == [100_000.0, None]
    assert logic.filter_over_budget(listings, None) == listings


def test_budget_penalty():
    assert logic.penalty_budget(GOOD_LISTING, USER_INPUT) == logic.NO_PENALTY
    penalty, flag, _ = logic.penalty_budget(listing(price=84_000.0), USER_INPUT)  # 5% over
    assert penalty == 12.5 and flag.startswith("Above budget")
    penalty, flag, _ = logic.penalty_budget(listing(price=96_000.0), USER_INPUT)  # 20% over
    assert penalty == 25 and flag.startswith("Well above budget")  # capped


def test_coe_penalty():
    assert logic.penalty_coe(GOOD_LISTING, USER_INPUT) == logic.NO_PENALTY
    assert logic.penalty_coe(listing(coe_left_months=24), USER_INPUT)[0] == 8  # 2 years short
    assert logic.penalty_coe(listing(coe_left_months=0), user(coe="A"))[0] == 20  # capped


def test_mileage_penalty():
    assert logic.penalty_mileage(listing(mileage_km=110_000.0), USER_INPUT)[0] == 5   # 10% over
    assert logic.penalty_mileage(listing(mileage_km=200_000.0), USER_INPUT)[0] == 15  # capped
    assert logic.penalty_mileage(listing(mileage_km=200_000.0), user(max_mileage=0)) == logic.NO_PENALTY


def test_year_penalty():
    assert logic.penalty_year(listing(reg_date="01 Jan 2017"), USER_INPUT)[0] == 3   # 1 year older
    assert logic.penalty_year(listing(reg_date="01 Jan 2010"), USER_INPUT)[0] == 10  # capped


def test_category_penalties():
    assert logic.penalty_transmission(listing(transmission="Manual"), USER_INPUT)[0] == 10
    assert logic.penalty_car_type(listing(car_type="sedan"), USER_INPUT)[0] == 10
    assert logic.penalty_car_type(listing(car_type="Luxury SUV"), USER_INPUT) == logic.NO_PENALTY
    assert logic.penalty_fuel_type(GOOD_LISTING, user(fuel_type="B"))[0] == 5
    assert logic.penalty_fuel_type(listing(fuel_type="Petrol-Electric"), user(fuel_type="B")) == logic.NO_PENALTY
    assert logic.penalty_brand(GOOD_LISTING, user(brand="Toyota"))[0] == 5
    assert logic.penalty_brand(GOOD_LISTING, user(brand="Honda Vezel")) == logic.NO_PENALTY


def test_seats_penalty():
    needs_seven = user(seater="B")
    assert logic.penalty_seats(listing(seats=5), needs_seven)[0] == 20
    assert logic.penalty_seats(listing(seats=8), needs_seven) == logic.NO_PENALTY  # more is fine


def test_missing_data_is_flagged_not_penalised():
    blank = listing(price=None, coe_left_months=None, mileage_km=None, reg_date=None,
                    transmission=None, car_type=None, fuel_type=None, make=None, seats=None)
    result = logic.match_preferences(blank, user(brand="Honda"))
    assert result["match_score"] == 100.0
    assert result["match_flags"] == []
    assert len(result["unknown_fields"]) == 9


def test_no_preference_is_skipped():
    bad = listing(transmission="Manual", car_type="sedan", reg_date="01 Jan 2005",
                  coe_left_months=6, seats=2)
    result = logic.match_preferences(bad, {"budget": 80_000.0})
    assert result["match_score"] == 100.0
    assert result["unknown_fields"] == []


def test_match_score_adds_penalties():
    # 5% over budget (12.5) + manual (10) + sedan (10) = 32.5
    result = logic.match_preferences(
        listing(price=84_000.0, transmission="Manual", car_type="sedan"), USER_INPUT)
    assert result["match_score"] == 67.5
    assert result["match_band"] == "Partial match"
    assert len(result["match_flags"]) == 3
    assert result["rejected"] is False


def test_match_bands():
    assert logic.match_band(100) == "Strong match"
    assert logic.match_band(91) == "Strong match"
    assert logic.match_band(91, unverified=2) == "Partial match"  # too much unverified data
    assert logic.match_band(90) == "Partial match"
    assert logic.match_band(65) == "Partial match"
    assert logic.match_band(64.9) == "Weak match"


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------

def points(check, **changes):
    """Risk points one check gives GOOD_LISTING with some fields changed."""
    return check(listing(**changes), TODAY)["points"]


def test_accident_risk():
    assert points(logic.risk_accident, accident_history=True) == 30
    assert points(logic.risk_accident, accident_history=False) == 0
    assert points(logic.risk_accident, accident_history=None) == 0  # unknown adds nothing


def test_service_records_risk():
    assert points(logic.risk_service_records, service_records="none") == 15
    assert points(logic.risk_service_records, service_records="partial") == 0
    assert points(logic.risk_service_records, service_records=None) == 0


def test_mileage_risk():
    assert points(logic.risk_mileage) == 0                          # about 9,700 km/year
    assert points(logic.risk_mileage, mileage_km=150_000.0) == 20   # about 24,000 km/year
    assert points(logic.risk_mileage, mileage_km=None) == 0
    # 2 months old with 5,000 km counts as 1 year old, not 30,000 km/year
    assert points(logic.risk_mileage, reg_date="10 Aug 2026", mileage_km=5_000.0) == 0


def test_owners_risk():
    assert points(logic.risk_owners, owners=3) == 10
    assert points(logic.risk_owners, owners=2) == 0
    assert points(logic.risk_owners, owners=None, num_owners=4) == 10  # AI fallback
    assert points(logic.risk_owners, owners=None) == 0


def test_car_age_risk():
    assert points(logic.risk_car_age) == 15                           # 6 full years
    assert points(logic.risk_car_age, reg_date="01 Jan 2023") == 7.5  # 3 full years
    assert points(logic.risk_car_age, reg_date="01 Jan 2010") == 25   # capped
    assert points(logic.risk_car_age, reg_date="01 Mar 2026") == 0    # under 1 year
    unknown = logic.risk_car_age(listing(reg_date=None), TODAY)
    assert unknown["points"] == 0 and unknown["reason"] == "Car age unknown"


def test_calculate_risk():
    risk, reasons, breakdown = logic.calculate_risk(GOOD_LISTING, TODAY)
    assert risk == 15
    assert reasons == ["Car is 6 years old (+15)"]
    assert [item["factor"] for item in breakdown] == [
        "Accident history", "Service records", "Mileage", "Previous owners", "Car age"]

    assert logic.calculate_risk({}, TODAY)[0] == 0  # nothing known, nothing added

    worst = listing(accident_history=True, service_records="none", mileage_km=300_000.0,
                    reg_date="01 Jan 2012", owners=4)
    risk, reasons, _ = logic.calculate_risk(worst, TODAY)
    assert risk == 100  # 30 + 15 + 20 + 10 + 25
    assert len(reasons) == 5


def test_classify_risk():
    assert logic.classify_risk(0) == "Low"
    assert logic.classify_risk(29) == "Low"
    assert logic.classify_risk(30) == "Medium"
    assert logic.classify_risk(59) == "Medium"
    assert logic.classify_risk(60) == "High"
    assert logic.classify_risk(100) == "High"


# ---------------------------------------------------------------------------
# evaluate
# ---------------------------------------------------------------------------

def test_evaluate_good_listing():
    result = logic.evaluate(GOOD_LISTING, USER_INPUT, TODAY)
    assert result["match_score"] == 100.0
    assert result["risk_score"] == 15
    assert result["risk_category"] == "Low"
    assert result["route"] == "Strong match"
    json.dumps(result)  # data_manager must be able to save it


def test_evaluate_risky_listing():
    risky = listing(accident_history=True, owners=3)
    result = logic.evaluate(risky, USER_INPUT, TODAY)
    assert result["risk_score"] == 55  # 30 + 10 + 15 for age
    assert result["risk_category"] == "Medium"
    assert len(result["risk_reasons"]) == 3


def test_evaluate_listing_with_no_ai_fields():
    # e.g. the AI left every field null: rules that need AI data are skipped
    scraped_only = {key: value for key, value in GOOD_LISTING.items()
                    if key not in ("accident_history", "service_records", "num_owners",
                                   "car_type", "seats")}
    result = logic.evaluate(scraped_only, USER_INPUT, TODAY)
    assert result["risk_score"] == 15
    assert "car type" in result["unknown_fields"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
