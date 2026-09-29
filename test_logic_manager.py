"""Tests for logic_manager using hardcoded AI-enriched listings.
No API or scraped data needed.

Run:        python test_logic_manager.py
In Docker:  docker run --rm inf1103-project python test_logic_manager.py
No output means every test passed; a failing test raises AssertionError.
"""
import json
from datetime import date

import logic_manager as logic
import schemas

TODAY = date(2026, 9, 29)  # fixed so age-based rules give the same result every run
CHOICES = {field: spec.get("choices") for field, spec in schemas.USER_INPUT_SCHEMA.items()}

# User: S$80k budget, SUV/MPV, 5 seats, automatic, 2018 or newer, 4+ years COE
USER_INPUT = {
    "car_type": ["suv", "mpv"],
    "budget": 80_000.0,
    "fuel_economy": CHOICES["fuel_economy"]["A"],
    "seater": CHOICES["seater"]["A"],
    "transmission": CHOICES["transmission"]["A"],
    "manufacturing_year": CHOICES["manufacturing_year"]["B"],
    "coe": CHOICES["coe"]["B"],
    "preferences": "",
}

# Based on a real Carousell listing (Honda Vezel), normalized by data_manager,
# plus the fields the AI adds. Matches every preference and has no risk.
GOOD_LISTING = {
    "platform": "carousell", "id": "9db899f2e6860214",
    "title": "Honda Vezel 1.5 X (A)", "url": "https://www.carousell.sg/p/-1455380493",
    "make": "Honda", "model": "Vezel", "price": 67_800.0, "mileage_km": 60_000.0,
    "reg_date": "28 Jul 2020", "coe_left_months": 60, "transmission": "Auto",
    "fuel_type": {"propellant": "Petrol"}, "owners": 1.0,
    # from the AI
    "accident_history": False, "service_records": "full", "num_owners": None,
    "car_type": "suv", "seats": 5, "other_issues": [],
}


def listing(**changes):
    """GOOD_LISTING with some fields changed."""
    return {**GOOD_LISTING, **changes}


def user(**changes):
    """USER_INPUT with some answers changed."""
    return {**USER_INPUT, **changes}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def test_preference_helpers():
    assert logic.preferred_seats(user(seater=CHOICES["seater"]["B"])) == 7
    assert logic.preferred_seats(user(seater=CHOICES["seater"]["C"])) == 8
    assert logic.preferred_min_coe_years(user(coe=CHOICES["coe"]["A"])) == 7
    assert logic.preferred_min_coe_years(user(coe=CHOICES["coe"]["C"])) is None
    assert logic.preferred_min_year(user(manufacturing_year=CHOICES["manufacturing_year"]["A"])) == 2022
    assert logic.preferred_min_year(user(manufacturing_year=CHOICES["manufacturing_year"]["C"])) is None
    assert logic.preferred_transmission(user(transmission=CHOICES["transmission"]["B"])) == "manual"
    assert logic.preferred_transmission(user(transmission=CHOICES["transmission"]["C"])) is None
    assert logic.preferred_car_types(user(car_type=[])) is None
    # questions io_manager does not ask yet
    assert logic.preferred_max_mileage(USER_INPUT) is None
    assert logic.preferred_fuel_type(USER_INPUT) is None
    assert logic.preferred_brand(USER_INPUT) is None
    assert logic.preferred_brand(user(brand="Toyota")) == "toyota"


def test_listing_helpers():
    assert logic.listing_reg_year(GOOD_LISTING) == 2020
    assert round(logic.listing_age_years(GOOD_LISTING, TODAY), 2) == 6.17
    assert logic.listing_coe_years(GOOD_LISTING) == 5
    assert logic.listing_transmission(listing(transmission="Automatic")) == "auto"
    assert logic.listing_transmission(listing(transmission="Manual")) == "manual"
    assert logic.listing_fuel_type(GOOD_LISTING) == "petrol"            # specs dict
    assert logic.listing_fuel_type(listing(fuel_type="Diesel")) == "diesel"  # plain text
    assert logic.listing_owners(listing(owners=None, num_owners=3)) == 3  # AI fallback
    assert logic.listing_brand(GOOD_LISTING) == "honda"

    empty = {}
    assert logic.listing_reg_year(empty) is None
    assert logic.listing_age_years(listing(reg_date="not a date"), TODAY) is None
    assert logic.listing_coe_years(empty) is None
    assert logic.listing_transmission(empty) is None
    assert logic.listing_fuel_type(empty) is None
    assert logic.listing_owners(empty) is None


def test_fuel_category():
    assert logic.fuel_category("Petrol-Electric") == "hybrid"
    assert logic.fuel_category("Diesel-Electric") == "hybrid"
    assert logic.fuel_category("Hybrid") == "hybrid"
    assert logic.fuel_category("Electric") == "electric"
    assert logic.fuel_category("Diesel") == "diesel"
    assert logic.fuel_category("Petrol") == "petrol"
    assert logic.fuel_category(None) is None


def test_issue_tables_match_schema():
    assert set(logic.ISSUE_RISK) == set(schemas.OTHER_ISSUE_TYPES)
    assert set(logic.ISSUE_LABELS) == set(schemas.OTHER_ISSUE_TYPES)


# ---------------------------------------------------------------------------
# Hard constraints
# ---------------------------------------------------------------------------

def test_budget_reject():
    assert logic.check_budget_reject(listing(price=88_000.0), USER_INPUT) is None  # exactly 10% over
    assert logic.check_budget_reject(listing(price=88_800.0), USER_INPUT) is not None  # 11% over
    assert logic.check_budget_reject(listing(price=None), USER_INPUT) is None


def test_seats_reject():
    needs_seven = user(seater=CHOICES["seater"]["B"])
    assert logic.check_seats_reject(listing(seats=5), needs_seven) is not None
    assert logic.check_seats_reject(listing(seats=7), needs_seven) is None
    assert logic.check_seats_reject(listing(seats=8), needs_seven) is None  # more is fine
    assert logic.check_seats_reject(listing(seats=None), needs_seven) is None


def test_coe_reject():
    needs_seven_years = user(coe=CHOICES["coe"]["A"])
    assert logic.check_coe_reject(listing(coe_left_months=42), needs_seven_years) is None  # exactly half
    assert logic.check_coe_reject(listing(coe_left_months=36), needs_seven_years) is not None
    assert logic.check_coe_reject(listing(coe_left_months=None), needs_seven_years) is None
    assert logic.check_coe_reject(listing(coe_left_months=12), user(coe=CHOICES["coe"]["C"])) is None


def test_all_reject_reasons_are_kept():
    bad = listing(price=100_000.0, seats=2, coe_left_months=12)
    assert len(logic.check_hard_constraints(bad, user(coe=CHOICES["coe"]["A"]))) == 3
    assert logic.check_hard_constraints(GOOD_LISTING, USER_INPUT) == []


# ---------------------------------------------------------------------------
# Soft penalties and match score
# ---------------------------------------------------------------------------

def test_budget_penalty():
    assert logic.penalty_budget(GOOD_LISTING, USER_INPUT) == logic.NO_PENALTY
    assert logic.penalty_budget(listing(price=84_000.0), USER_INPUT)[0] == 12.5  # 5% over
    assert logic.penalty_budget(listing(price=88_000.0), USER_INPUT)[0] == 25    # 10% over
    assert logic.penalty_budget(listing(price=120_000.0), USER_INPUT)[0] == 25   # capped


def test_coe_penalty():
    assert logic.penalty_coe(listing(coe_left_months=24), USER_INPUT)[0] == 8   # 2 years short
    assert logic.penalty_coe(listing(coe_left_months=0), user(coe=CHOICES["coe"]["A"]))[0] == 20  # capped


def test_mileage_penalty():
    max_100k = user(max_mileage_km=100_000)
    assert logic.penalty_mileage(listing(mileage_km=110_000.0), max_100k)[0] == 5   # 10% over
    assert logic.penalty_mileage(listing(mileage_km=200_000.0), max_100k)[0] == 15  # capped
    assert logic.penalty_mileage(listing(mileage_km=200_000.0), USER_INPUT) == logic.NO_PENALTY


def test_year_penalty():
    assert logic.penalty_year(listing(reg_date="01 Jan 2017"), USER_INPUT)[0] == 3   # 1 year older
    assert logic.penalty_year(listing(reg_date="01 Jan 2010"), USER_INPUT)[0] == 10  # capped


def test_category_penalties():
    assert logic.penalty_transmission(listing(transmission="Manual"), USER_INPUT)[0] == 10
    assert logic.penalty_car_type(listing(car_type="sedan"), USER_INPUT)[0] == 10
    assert logic.penalty_car_type(listing(car_type="Luxury SUV"), USER_INPUT) == logic.NO_PENALTY
    assert logic.penalty_fuel_type(GOOD_LISTING, user(fuel_type="Hybrid"))[0] == 5
    assert logic.penalty_fuel_type(listing(fuel_type="Petrol-Electric"), user(fuel_type="Hybrid")) == logic.NO_PENALTY
    assert logic.penalty_brand(GOOD_LISTING, user(brand="Toyota"))[0] == 5
    assert logic.penalty_brand(GOOD_LISTING, user(brand="Honda Vezel")) == logic.NO_PENALTY


def test_missing_data_is_flagged_not_penalised():
    blank = listing(price=None, coe_left_months=None, mileage_km=None, reg_date=None,
                    transmission=None, car_type=None, fuel_type=None, make=None)
    prefs = user(max_mileage_km=100_000, fuel_type="Petrol", brand="Honda")
    result = logic.match_preferences(blank, prefs)
    assert result["match_score"] == 100.0
    assert result["match_flags"] == []
    assert len(result["unknown_fields"]) == 8


def test_no_preference_is_skipped():
    bad = listing(transmission="Manual", car_type="sedan", reg_date="01 Jan 2005", coe_left_months=6)
    result = logic.match_preferences(bad, {"budget": 80_000.0})
    assert result["match_score"] == 100.0
    assert result["unknown_fields"] == []


def test_match_bands():
    assert logic.match_band(100) == "Strong match"
    assert logic.match_band(91) == "Strong match"   # one small miss (95) stays strong
    assert logic.match_band(90) == "Partial match"  # one big miss drops to partial
    assert logic.match_band(65) == "Partial match"
    assert logic.match_band(64.9) == "Weak match"


def test_match_score_adds_penalties():
    # 5% over budget (12.5) + manual (10) + sedan (10) = 32.5
    result = logic.match_preferences(
        listing(price=84_000.0, transmission="Manual", car_type="sedan"), USER_INPUT)
    assert result["match_score"] == 67.5
    assert result["match_band"] == "Partial match"
    assert len(result["match_flags"]) == 3
    assert result["rejected"] is False


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------

def risk_of(**changes):
    return logic.calculate_risk(listing(**changes), TODAY)[0]


def test_risk_points():
    assert risk_of() == 0
    assert risk_of(accident_history=True) == 30
    assert risk_of(accident_history=None) == 0      # unknown adds nothing
    assert risk_of(service_records="none") == 15
    assert risk_of(service_records=None) == 0
    assert risk_of(mileage_km=150_000.0) == 20      # about 24k km/year
    assert risk_of(owners=3.0) == 10
    assert risk_of(owners=2.0) == 0
    assert risk_of(other_issues=["ex_phv_taxi", "tyres"]) == 15


def test_new_car_mileage_not_flagged():
    # 2 months old with 5,000 km is treated as 1 year old, not 30,000 km/year
    assert risk_of(reg_date="29 Jul 2026", mileage_km=5_000.0) == 0


def test_risk_caps():
    assert risk_of(other_issues=["flood_damage", "engine_gearbox", "aircon"]) == 30
    assert risk_of(other_issues=["tyres", "tyres", "not_a_real_issue"]) == 5
    everything = dict(accident_history=True, service_records="none", mileage_km=250_000.0,
                      owners=4.0, other_issues=["flood_damage", "engine_gearbox"])
    assert risk_of(**everything) == 100  # 105 capped at 100


def test_classify_risk():
    assert logic.classify_risk(0) == "Low"
    assert logic.classify_risk(29) == "Low"
    assert logic.classify_risk(30) == "Medium"
    assert logic.classify_risk(59) == "Medium"
    assert logic.classify_risk(60) == "High"
    assert logic.classify_risk(100) == "High"


# ---------------------------------------------------------------------------
# evaluate / score / route
# ---------------------------------------------------------------------------

def test_evaluate_good_listing():
    result = logic.evaluate(GOOD_LISTING, USER_INPUT, TODAY)
    assert result["id"] == "9db899f2e6860214"
    assert result["rejected"] is False
    assert result["match_score"] == 100.0
    assert result["risk_category"] == "Low"
    assert result["route"] == "Strong match"
    json.dumps(result)  # data_manager must be able to save it


def test_evaluate_rejected_listing_keeps_reasons():
    result = logic.evaluate(listing(price=100_000.0), USER_INPUT, TODAY)
    assert result["rejected"] is True
    assert result["route"] == "Rejected"
    assert "over budget" in result["reject_reasons"][0]


def test_evaluate_risky_listing():
    risky = listing(accident_history=True, owners=3.0, other_issues=["flood_damage"])
    result = logic.evaluate(risky, USER_INPUT, TODAY)
    assert result["risk_score"] == 60
    assert result["risk_category"] == "High"
    assert len(result["risk_reasons"]) == 3


def test_evaluate_listing_with_no_ai_fields():
    # e.g. the AI call failed: rules that need AI data are skipped, nothing crashes
    scraped_only = {key: value for key, value in GOOD_LISTING.items()
                    if key not in ("accident_history", "service_records", "num_owners",
                                   "car_type", "seats", "other_issues")}
    result = logic.evaluate(scraped_only, USER_INPUT, TODAY)
    assert result["rejected"] is False
    assert result["risk_score"] == 0
    assert "car type" in result["unknown_fields"]


def test_score_and_route():
    assert logic.score(listing(transmission="Manual"), USER_INPUT) == 90.0
    assert logic.route({"rejected": True, "match_band": "Strong match"}) == "Rejected"
    assert logic.route({"rejected": False, "match_band": "Weak match"}) == "Weak match"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
