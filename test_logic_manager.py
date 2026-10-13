"""
test_logic.py — logic_manager verification, no API required.

Run:
    python test_logic.py

Exits non-zero on the first failure. Also usable with pytest:
    pytest test_logic.py
"""

from datetime import date

import src.logic_manager as logic


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

TODAY = date(2025, 6, 1)   # fixed so age/mileage checks are repeatable


def full_record():
    """A complete, well-specified listing — good match, low risk."""
    return {
        "platform": "sgcarmart",
        "id": "abc123",
        "url": "https://example.com/car",
        "title": "2021 Toyota Sienta 1.5",
        "make": "Toyota",
        "model": "Sienta",
        "car_type": "MPV",
        "price": 88000.0,
        "mileage_km": 40000.0,
        "reg_date": "01 Jun 2021",
        "coe_left_months": 72,
        "depreciation_yr": 9000.0,
        "owners": 1,
        "transmission": "Automatic",
        "fuel_type": "Petrol",
        "seats": 7,
        "accident_history": False,
        "service_records": "full",
        "num_owners": 1,
    }


def bare_record():
    """A listing with almost no information — everything unknown."""
    return {
        "platform": "carousell",
        "id": "xyz789",
        "url": "https://example.com/car2",
        "title": "Used car",
        "make": "Honda",
        "model": "Fit",
        "price": None,
        "mileage_km": None,
        "reg_date": None,
        "coe_left_months": None,
        "owners": None,
        "transmission": None,
        "fuel_type": None,
    }


def sample_user_input():
    """A full set of preferences matching USER_INPUT_SCHEMA answers."""
    return {
        "car_type": ["mpv"],
        "budget": 100000.0,
        "fuel_economy": "Moderate efficiency",
        "seater": "Mid-size (7-seater)",
        "transmission": "Automatic transmission",
        "manufacturing_year": "Recent models only (2022 and newer)",
        "coe": "High remaining COE (7+ years remaining)",
        "max_mileage": 80000,
        "fuel_type": "Petrol",
        "brand": "toyota",
        "preferences": "",
    }


def no_preference_input():
    """User with no strong preferences at all."""
    return {
        "car_type": [],
        "budget": 0,
        "fuel_economy": "",
        "seater": "No preference",
        "transmission": "No preference / either is acceptable",
        "manufacturing_year": "No preference",
        "coe": "Any remaining COE is acceptable (0-10 years remaining)",
        "max_mileage": 0,
        "fuel_type": "No preference",
        "brand": "",
        "preferences": "",
    }


# ---------------------------------------------------------------------------
# Test harness
# ---------------------------------------------------------------------------

PASSED = 0
FAILED = 0


def check(name, fn):
    global PASSED, FAILED
    try:
        fn()
    except AssertionError as e:
        FAILED += 1
        print(f"  FAIL  {name}")
        if str(e):
            print(f"        {e}")
    except Exception as e:
        FAILED += 1
        print(f"  ERROR {name}: {type(e).__name__}: {e}")
    else:
        PASSED += 1
        print(f"  ok    {name}")


# ---------------------------------------------------------------------------
# 1. Preference helpers
# ---------------------------------------------------------------------------

def test_preferred_seats():
    assert logic.preferred_seats(sample_user_input()) == 7
    assert logic.preferred_seats(no_preference_input()) is None


def test_preferred_min_coe_years():
    assert logic.preferred_min_coe_years(sample_user_input()) == 7
    assert logic.preferred_min_coe_years(no_preference_input()) is None


def test_preferred_min_year():
    assert logic.preferred_min_year(sample_user_input()) == 2022
    assert logic.preferred_min_year(no_preference_input()) is None


def test_preferred_transmission():
    assert logic.preferred_transmission(sample_user_input()) == "auto"
    assert logic.preferred_transmission(no_preference_input()) is None


def test_preferred_fuel_type():
    assert logic.preferred_fuel_type(sample_user_input()) == "petrol"
    assert logic.preferred_fuel_type(no_preference_input()) is None


def test_preferred_car_types():
    assert logic.preferred_car_types(sample_user_input()) == ["mpv"]
    assert logic.preferred_car_types(no_preference_input()) is None


def test_preferred_max_mileage():
    assert logic.preferred_max_mileage(sample_user_input()) == 80000
    assert logic.preferred_max_mileage(no_preference_input()) is None
    assert logic.preferred_max_mileage({"max_mileage": 0}) is None
    assert logic.preferred_max_mileage({}) is None


def test_preferred_brand():
    assert logic.preferred_brand(sample_user_input()) == "toyota"
    assert logic.preferred_brand(no_preference_input()) is None


# ---------------------------------------------------------------------------
# 2. Listing helpers
# ---------------------------------------------------------------------------

def test_listing_reg_year():
    assert logic.listing_reg_year(full_record()) == 2021
    assert logic.listing_reg_year(bare_record()) is None


def test_listing_age_years():
    age = logic.listing_age_years(full_record(), today=TODAY)
    assert 3.9 < age < 4.1, age
    assert logic.listing_age_years(bare_record(), today=TODAY) is None


def test_listing_coe_years():
    assert logic.listing_coe_years(full_record()) == 6.0
    assert logic.listing_coe_years(bare_record()) is None


def test_listing_transmission():
    assert logic.listing_transmission({"transmission": "Automatic"}) == "auto"
    assert logic.listing_transmission({"transmission": "Manual"}) == "manual"
    assert logic.listing_transmission({"transmission": None}) is None


def test_listing_fuel_type():
    assert logic.listing_fuel_type({"fuel_type": "Petrol"}) == "petrol"
    assert logic.listing_fuel_type({"fuel_type": {"propellant": "Petrol"}}) == "petrol"
    assert logic.listing_fuel_type({"fuel_type": None}) is None


def test_listing_owners():
    assert logic.listing_owners({"owners": 2}) == 2
    assert logic.listing_owners({"owners": None, "num_owners": 3}) == 3
    assert logic.listing_owners({}) is None


def test_listing_brand():
    assert logic.listing_brand({"make": "Toyota"}) == "toyota"
    assert logic.listing_brand({}) is None


# ---------------------------------------------------------------------------
# 3. Soft penalties — each returns (penalty, flag, unknown, wanted)
# ---------------------------------------------------------------------------

def test_penalty_budget():
    ui = {"budget": 100000.0}
    # under budget -> no penalty, wanted=True
    assert logic.penalty_budget({"price": 90000.0}, ui) == (0, None, None, True)
    # 5% over -> 12.5
    p, flag, unknown, wanted = logic.penalty_budget({"price": 105000.0}, ui)
    assert p == 12.5, p
    assert "Above budget" in flag
    assert wanted is True
    # 50% over -> capped at 25
    p, flag, _, _ = logic.penalty_budget({"price": 150000.0}, ui)
    assert p == 25.0, p
    assert "Well above budget" in flag
    # missing price -> unknown, no penalty
    assert logic.penalty_budget({"price": None}, ui) == (0, None, "price", True)
    # no budget set -> NO_PENALTY
    assert logic.penalty_budget({"price": 90000.0}, {}) == logic.NO_PENALTY


def test_penalty_coe():
    ui = {"coe": "High remaining COE (7+ years remaining)"}
    # 6 years left, need 7 -> 1 year short -> 4 points
    p, flag, _, wanted = logic.penalty_coe({"coe_left_months": 72}, ui)
    assert p == 4, p
    assert wanted is True
    # plenty of COE -> no penalty
    assert logic.penalty_coe({"coe_left_months": 120}, ui) == (0, None, None, True)
    # missing COE -> unknown
    assert logic.penalty_coe({"coe_left_months": None}, ui) == (0, None, "COE left", True)


def test_penalty_mileage():
    ui = {"max_mileage": 80000}
    # 10% over -> 5 points
    p, flag, _, wanted = logic.penalty_mileage({"mileage_km": 88000}, ui)
    assert p == 5, p
    assert wanted is True
    # under max -> no penalty
    assert logic.penalty_mileage({"mileage_km": 60000}, ui) == (0, None, None, True)
    # missing -> unknown
    assert logic.penalty_mileage({"mileage_km": None}, ui) == (0, None, "mileage", True)


def test_penalty_year():
    ui = {"manufacturing_year": "Recent models only (2022 and newer)"}
    # 2020, need 2022 -> 2 years older -> 6 points
    p, flag, _, wanted = logic.penalty_year({"reg_date": "01 Jun 2020"}, ui)
    assert p == 6, p
    assert wanted is True
    # 2023 -> no penalty
    assert logic.penalty_year({"reg_date": "01 Jun 2023"}, ui) == (0, None, None, True)
    # missing reg_date -> unknown
    assert logic.penalty_year({"reg_date": None}, ui) == (0, None, "registration year", True)


def test_penalty_transmission():
    ui = {"transmission": "Automatic transmission"}
    assert logic.penalty_transmission({"transmission": "Automatic"}, ui) == (0, None, None, True)
    p, _, _, _ = logic.penalty_transmission({"transmission": "Manual"}, ui)
    assert p == logic.TRANSMISSION_PENALTY


def test_penalty_car_type():
    ui = {"car_type": ["mpv"]}
    assert logic.penalty_car_type({"car_type": "MPV"}, ui) == (0, None, None, True)
    assert logic.penalty_car_type({"car_type": "Luxury MPV"}, ui) == (0, None, None, True)
    p, _, _, _ = logic.penalty_car_type({"car_type": "Sedan"}, ui)
    assert p == logic.CAR_TYPE_PENALTY


def test_penalty_fuel_type():
    ui = {"fuel_type": "Petrol"}
    assert logic.penalty_fuel_type({"fuel_type": "Petrol"}, ui) == (0, None, None, True)
    # hybrid counts as a mismatch against petrol
    p, _, _, _ = logic.penalty_fuel_type({"fuel_type": "petrol-electric"}, ui)
    assert p == logic.FUEL_TYPE_PENALTY, p
    p, _, _, _ = logic.penalty_fuel_type({"fuel_type": "Diesel"}, ui)
    assert p == logic.FUEL_TYPE_PENALTY


def test_penalty_brand():
    ui = {"brand": "toyota"}
    assert logic.penalty_brand({"make": "Toyota", "model": "Sienta"}, ui) == (0, None, None, True)
    p, _, _, _ = logic.penalty_brand({"make": "Honda", "model": "Fit"}, ui)
    assert p == logic.BRAND_PENALTY


def test_penalty_seats():
    ui = {"seater": "Mid-size (7-seater)"}
    assert logic.penalty_seats({"seats": 7}, ui) == (0, None, None, True)
    assert logic.penalty_seats({"seats": 8}, ui) == (0, None, None, True)
    p, _, _, _ = logic.penalty_seats({"seats": 5}, ui)
    assert p == logic.SEATS_PENALTY
    # missing seats -> unknown, wanted=True
    assert logic.penalty_seats({"seats": None}, ui) == (0, None, "seats", True)
    # no preference -> NO_PENALTY, wanted=False
    assert logic.penalty_seats({"seats": None}, {"seater": "No preference"}) == logic.NO_PENALTY


def test_penalty_wanted_false_when_no_preference():
    """When the user has no preference, wanted should be False."""
    assert logic.penalty_budget({"price": 100}, {}) == logic.NO_PENALTY
    assert logic.penalty_seats({"seats": 5}, {"seater": "No preference"}) == logic.NO_PENALTY
    assert logic.penalty_brand({"make": "Toyota"}, {"brand": ""}) == logic.NO_PENALTY


def test_penalty_wanted_true_when_user_specified():
    """When the user specified a preference, wanted should be True."""
    assert logic.penalty_seats({"seats": 7}, {"seater": "Mid-size (7-seater)"})[3] is True
    assert logic.penalty_budget({"price": 90000}, {"budget": 100000})[3] is True


# ---------------------------------------------------------------------------
# 4. match_preferences
# ---------------------------------------------------------------------------

def test_match_preferences_full():
    result = logic.match_preferences(full_record(), sample_user_input())
    assert 0 <= result["match_score"] <= 100
    assert result["match_band"] in ("Strong match", "Partial match", "Weak match")
    assert isinstance(result["match_flags"], list)
    assert isinstance(result["match_breakdown"], list)
    assert len(result["match_breakdown"]) == len(logic.SOFT_CHECKS)


def test_match_preferences_no_prefs():
    result = logic.match_preferences(full_record(), no_preference_input())
    assert result["match_score"] == 100.0, result["match_score"]
    assert result["match_flags"] == []


def test_match_preferences_all_missing():
    result = logic.match_preferences(bare_record(), sample_user_input())
    # missing fields now cost a small unknown penalty, but score stays above 0
    assert result["match_score"] > 0


def test_match_preferences_breakdown_has_wanted():
    result = logic.match_preferences(full_record(), sample_user_input())
    for item in result["match_breakdown"]:
        assert "wanted" in item, item
        assert "unknown_penalty" in item, item


# ---------------------------------------------------------------------------
# 5. Risk checks
# ---------------------------------------------------------------------------

def test_risk_accident():
    assert logic.risk_accident({"accident_history": True})["points"] == logic.ACCIDENT_RISK
    assert logic.risk_accident({"accident_history": False})["points"] == 0
    assert logic.risk_accident({})["points"] == 0


def test_risk_service_records():
    assert logic.risk_service_records({"service_records": "none"})["points"] == logic.NO_SERVICE_RECORD_RISK
    assert logic.risk_service_records({"service_records": "partial"})["points"] == logic.PARTIAL_SERVICE_RISK
    assert logic.risk_service_records({"service_records": "full"})["points"] == 0
    r = logic.risk_service_records({"service_records": None})
    assert r["points"] == logic.UNKNOWN_SERVICE_RISK
    assert r["unknown"] is True


def test_risk_mileage():
    # missing mileage -> unknown
    r = logic.risk_mileage({"mileage_km": None}, today=TODAY)
    assert r["points"] == logic.UNKNOWN_MILEAGE_RISK
    assert r["unknown"] is True

    # low: 40000 km / 4 yr = 10000 km/yr -> no risk
    r = logic.risk_mileage({"mileage_km": 40000, "reg_date": "01 Jun 2021"}, today=TODAY)
    assert r["points"] == 0, r

    # medium: 70000 km / 4 yr = 17500 km/yr -> medium (between 15k and 20k)
    r = logic.risk_mileage({"mileage_km": 70000, "reg_date": "01 Jun 2021"}, today=TODAY)
    assert r["points"] == logic.MEDIUM_MILEAGE_RISK, r

    # high: 120000 km / 4 yr = 30000 km/yr -> high
    r = logic.risk_mileage({"mileage_km": 120000, "reg_date": "01 Jun 2021"}, today=TODAY)
    assert r["points"] == logic.HIGH_MILEAGE_RISK, r


def test_risk_owners():
    assert logic.risk_owners({"owners": 1})["points"] == 0
    assert logic.risk_owners({"owners": 3})["points"] == logic.MULTIPLE_OWNERS_RISK
    r = logic.risk_owners({})
    assert r["points"] == logic.UNKNOWN_OWNERS_RISK
    assert r["unknown"] is True


def test_risk_car_age():
    # 4 years old -> 6 points (1.5 * 4)
    r = logic.risk_car_age({"reg_date": "01 Jun 2021"}, today=TODAY)
    assert r["points"] == 6, r

    # 20 years old -> capped at 15
    r = logic.risk_car_age({"reg_date": "01 Jun 2005"}, today=TODAY)
    assert r["points"] == logic.CAR_AGE_MAX_RISK

    # no reg_date -> unknown
    r = logic.risk_car_age({}, today=TODAY)
    assert r["points"] == logic.UNKNOWN_CAR_AGE_RISK
    assert r["unknown"] is True


# ---------------------------------------------------------------------------
# 6. calculate_risk / classify_risk
# ---------------------------------------------------------------------------

def test_calculate_risk_clean_car():
    score, reasons, breakdown = logic.calculate_risk(full_record(), today=TODAY)
    assert score >= 0
    assert len(breakdown) == len(logic.RISK_CHECKS)
    assert isinstance(reasons, list)


def test_calculate_risk_capped():
    # a terrible car should cap at MAX_RISK
    bad = {
        "accident_history": True,
        "service_records": "none",
        "mileage_km": 500000,
        "reg_date": "01 Jun 2005",
        "owners": 5,
    }
    score, _, _ = logic.calculate_risk(bad, today=TODAY)
    assert score == logic.MAX_RISK


def test_classify_risk():
    assert logic.classify_risk(0) == "Low"
    assert logic.classify_risk(logic.LOW_RISK_MAX) == "Low"
    assert logic.classify_risk(logic.LOW_RISK_MAX + 1) == "Medium"
    assert logic.classify_risk(logic.MEDIUM_RISK_MAX) == "Medium"
    assert logic.classify_risk(logic.MEDIUM_RISK_MAX + 1) == "High"
    assert logic.classify_risk(100) == "High"


# ---------------------------------------------------------------------------
# 7. calculate_confidence / confidence_band
# ---------------------------------------------------------------------------

def test_confidence_full_record():
    score, breakdown = logic.calculate_confidence(full_record())
    assert score == 100, score
    assert all(item["verified"] for item in breakdown)


def test_confidence_bare_record():
    score, breakdown = logic.calculate_confidence(bare_record())
    assert score == 0, score
    assert not any(item["verified"] for item in breakdown)


def test_confidence_partial():
    record = full_record()
    del record["mileage_km"]
    del record["coe_left_months"]
    score, _ = logic.calculate_confidence(record)
    expected = 100 - logic.CONFIDENCE_WEIGHTS["mileage_km"] \
                   - logic.CONFIDENCE_WEIGHTS["coe_left_months"]
    assert score == expected, (score, expected)


def test_confidence_band():
    assert logic.confidence_band(100) == "High"
    assert logic.confidence_band(logic.CONFIDENCE_HIGH_MIN) == "High"
    assert logic.confidence_band(logic.CONFIDENCE_HIGH_MIN - 1) == "Medium"
    assert logic.confidence_band(logic.CONFIDENCE_MEDIUM_MIN) == "Medium"
    assert logic.confidence_band(logic.CONFIDENCE_MEDIUM_MIN - 1) == "Low"
    assert logic.confidence_band(0) == "Low"


# ---------------------------------------------------------------------------
# 8. rank_score / score
# ---------------------------------------------------------------------------

def test_rank_score():
    final, breakdown = logic.rank_score(100, 0, 100)
    # 0.6*100 + 0.4*100 = 100 base, multiplier 1.0 -> 100
    assert final == 100.0, final
    assert breakdown["match_contribution"] == 60.0
    assert breakdown["risk_contribution"] == 40.0

    final, _ = logic.rank_score(0, 100, 0)
    # base = 0, multiplier = 0.5 -> 0
    assert final == 0.0, final


def test_score_public_helper():
    s = logic.score(full_record(), sample_user_input(), today=TODAY)
    assert isinstance(s, float)
    assert 0 <= s <= 100


# ---------------------------------------------------------------------------
# 9. route
# ---------------------------------------------------------------------------

def test_route_returns_match_band():
    band = logic.route(full_record(), sample_user_input(), today=TODAY)
    assert band in ("Strong match", "Partial match", "Weak match")


# ---------------------------------------------------------------------------
# 10. evaluate end-to-end
# ---------------------------------------------------------------------------

def test_evaluate_shape():
    record = full_record()
    record["seats"] = 7  # ensure present
    ev = logic.evaluate(record, sample_user_input(), today=TODAY)

    for key in (
        "platform", "id", "title", "url", "price",
        "match_score", "match_band", "match_flags", "match_breakdown",
        "risk_score", "risk_category", "risk_reasons", "risk_breakdown",
        "confidence", "confidence_band", "confidence_breakdown",
        "warnings", "rank_score", "rank_breakdown", "route",
    ):
        assert key in ev, f"missing key: {key}"

    assert ev["risk_category"] in ("Low", "Medium", "High")
    assert ev["confidence_band"] in ("High", "Medium", "Low")
    assert ev["route"] in ("Strong match", "Partial match", "Weak match")


# ---------------------------------------------------------------------------
# 11. recommend_insurance
# ---------------------------------------------------------------------------

def test_insurance_high_price():
    r = logic.recommend_insurance({"price": 100000, "coe_left_months": 60})
    assert r["recommended_coverage"] == "comprehensive"


def test_insurance_low_price_short_coe():
    r = logic.recommend_insurance({"price": 15000, "coe_left_months": 12})
    assert r["recommended_coverage"] == "third_party_only"


def test_insurance_missing_info():
    r = logic.recommend_insurance({"price": None, "coe_left_months": 60})
    assert r["recommended_coverage"] is None


# ---------------------------------------------------------------------------
# 12. evaluate_recommendations end-to-end
# ---------------------------------------------------------------------------

def test_evaluate_recommendations_smoke():
    listings = [full_record(), bare_record()]
    ai_response = {
        "recommended": [
            {
                "platform": "sgcarmart",
                "id": "abc123",
                "reason": "Good fit for your MPV needs.",
                "accident_history": False,
                "service_records": "full",
                "num_owners": 1,
                "car_type": "mpv",
                "seats": 7,
            },
            {
                "platform": "carousell",
                "id": "xyz789",
                "reason": "Budget pick.",
                "accident_history": None,
                "service_records": None,
                "num_owners": None,
                "car_type": None,
                "seats": None,
            },
        ]
    }
    results = logic.evaluate_recommendations(
        ai_response, listings, sample_user_input(), today=TODAY
    )
    assert len(results) == 2
    # results sorted descending by rank_score
    assert results[0]["rank_score"] >= results[1]["rank_score"]
    # ranks assigned 1..N
    assert [r["rank"] for r in results] == [1, 2]
    for r in results:
        assert "insurance" in r
        assert "listing" in r
        assert "ai_reason" in r


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    tests = [
        # preference helpers
        test_preferred_seats, test_preferred_min_coe_years, test_preferred_min_year,
        test_preferred_transmission, test_preferred_fuel_type,
        test_preferred_car_types, test_preferred_max_mileage, test_preferred_brand,
        # listing helpers
        test_listing_reg_year, test_listing_age_years, test_listing_coe_years,
        test_listing_transmission, test_listing_fuel_type,
        test_listing_owners, test_listing_brand,
        # soft penalties
        test_penalty_budget, test_penalty_coe, test_penalty_mileage,
        test_penalty_year, test_penalty_transmission, test_penalty_car_type,
        test_penalty_fuel_type, test_penalty_brand, test_penalty_seats,
        test_penalty_wanted_false_when_no_preference,
        test_penalty_wanted_true_when_user_specified,
        # match
        test_match_preferences_full, test_match_preferences_no_prefs,
        test_match_preferences_all_missing,
        test_match_preferences_breakdown_has_wanted,
        # risk
        test_risk_accident, test_risk_service_records, test_risk_mileage,
        test_risk_owners, test_risk_car_age,
        test_calculate_risk_clean_car, test_calculate_risk_capped, test_classify_risk,
        # confidence
        test_confidence_full_record, test_confidence_bare_record,
        test_confidence_partial, test_confidence_band,
        # ranking
        test_rank_score, test_score_public_helper,
        # route
        test_route_returns_match_band,
        # evaluate
        test_evaluate_shape,
        # insurance
        test_insurance_high_price, test_insurance_low_price_short_coe,
        test_insurance_missing_info,
        # end-to-end
        test_evaluate_recommendations_smoke,
    ]

    print(f"Running {len(tests)} logic_manager tests...\n")
    for fn in tests:
        check(fn.__name__, fn)

    print()
    print(f"{PASSED} passed, {FAILED} failed")
    if FAILED:
        raise SystemExit(1)


if __name__ == "__main__":
    main()