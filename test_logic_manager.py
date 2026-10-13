"""
Standalone test script for logic_manager.py.

Run:
    python test_logic_manager.py
    (or)  python -m test_logic_manager

No network, no API key, no scraping required.
Exit code 0 = all tests passed. Exit code 1 = at least one failure.

Covers:
  - filter_over_budget
  - merge_assessment (AI response -> listing gaps filled)
  - match_preferences (soft penalties) - includes per-check firing tests  # NEW
  - calculate_risk / calculate_confidence / rank_score
  - per-branch risk tests (partial service, medium mileage, unknown owners)  # NEW
  - confidence_band thresholds  # NEW
  - score() wrapper  # NEW
  - evaluate / evaluate_recommendations (hardcoded AI response)
  - recommend_insurance
"""

from datetime import date

import logic_manager as logic


# ---------------------------------------------------------------------------
# Tiny assertion harness (no pytest)
# ---------------------------------------------------------------------------

_PASSED = 0
_FAILED = 0
_FAILURES = []


def check(condition, message):
    """Assert `condition`; record pass/fail without raising."""
    global _PASSED, _FAILED
    if condition:
        _PASSED += 1
    else:
        _FAILED += 1
        _FAILURES.append(message)


def section(title):
    print(f"\n== {title} ==")


# ---------------------------------------------------------------------------
# Fixtures (hardcoded, no network)
#
# IMPORTANT: these are RAW NORMALISED LISTINGS - the shape that comes out of
# data_manager.normalize_listings, BEFORE the AI assessment has been merged in.
# They deliberately do NOT contain accident_history, service_records or seats.
#
# calculate_confidence / calculate_risk / match_preferences must be called on
# ENRICHED records (listing + AI assessment), which is what
# logic.evaluate_recommendations does internally. The `enrich()` helper below
# replicates that step so the tests mirror production.
# ---------------------------------------------------------------------------

TODAY = date(2025, 1, 1)

# A clean Toyota matching most preferences.
TOYOTA = {
    "id": "abc123",
    "platform": "sgcarmart",
    "title": "Toyota Corolla Altis 1.6A",
    "url": "https://example.com/toyota",
    "make": "Toyota",
    "model": "Corolla Altis",
    "car_type": "sedan",
    "price": 78_000.0,
    "mileage_km": 60_000.0,
    "reg_date": "15 Mar 2021",
    "coe_left_months": 72,
    "owners": 1,
    "transmission": "Auto",
    "fuel_type": "Petrol",
    "description": "Full service records. Accident free. Single owner.",
}

# A Honda with several missing fields (exercises unknown penalties).
HONDA = {
    "id": "def456",
    "platform": "carousell",
    "title": "Honda Civic 1.5 VTEC",
    "url": "https://example.com/honda",
    "make": "Honda",
    "model": "Civic",
    "car_type": "sedan",
    "price": 95_000.0,
    "mileage_km": None,
    "reg_date": "20 Jan 2022",
    "coe_left_months": 84,
    "owners": None,
    "transmission": "Auto",
    "fuel_type": "Petrol",
    "description": "Well maintained.",
}

# A Carousell listing that looks exactly like the scraped output you showed:
# car_type, mileage_km and owners are all null (Carousell doesn't expose them).
FIT_HYBRID = {
    "make": "Honda",
    "model": "Fit Hybrid",
    "transmission": "Auto",
    "description": "20km/L, 1 owner pristine condition. Buy and drive away with ease",
    "url": "https://www.carousell.sg/p/-1467031627",
    "platform": "carousell",
    "id": "434da4bcab491b86",
    "title": "Honda Fit Hybrid 1.5 [2017 FL] (A)",
    "car_type": None,
    "price": 38888.0,
    "mileage_km": None,
    "reg_date": "26 Dec 2018",
    "coe_left_months": 24,
    "depreciation_yr": 15539.0,
    "owners": None,
    "fuel_type": "Hybrid",
}

# An over-mileage junker that should be filtered out pre-AI.
JUNKER = {
    "id": "junk000",
    "platform": "sgcarmart",
    "title": "Old Clunker",
    "url": "https://example.com/junker",
    "make": "Nissan",
    "model": "Sunny",
    "car_type": "sedan",
    "price": 15_000.0,
    "mileage_km": 620_000.0,
    "reg_date": "01 Jan 2010",
    "coe_left_months": 6,
    "owners": 4,
    "transmission": "Manual",
    "fuel_type": "Petrol",
}

# A minimal, valid user_input record.
USER_INPUT = {
    "new_or_load": "Search for new recommendations",
    "car_type": ["sedan"],
    "budget": 100_000.0,
    "fuel_economy": "No preference",
    "seater": "A",                    # 5-seater
    "transmission": "A",              # auto
    "manufacturing_year": "B",        # 2018
    "coe": "B",                       # 4+ years
    "max_mileage": 100_000,
    "fuel_type": "A",                 # petrol
    "brand": "toyota",
    "preferences": "low mileage, good condition",
}

# Hardcoded AI response referencing the listings above.
AI_RESPONSE = {
    "recommended": [
        {
            "platform": "sgcarmart",
            "id": "abc123",
            "reason": "Fits budget, single owner, full service history.",
            "accident_history": False,
            "service_records": "full",
            "num_owners": 1,
            "seats": 5,
            "car_type": "sedan",
        },
        {
            "platform": "carousell",
            "id": "def456",
            "reason": "Newer registration, but mileage unstated.",
            "accident_history": None,
            "service_records": "partial",
            "num_owners": None,
            "seats": 5,
            "car_type": "sedan",
        },
        {   # deliberately bogus id - should be dropped by evaluate_recommendations
            "platform": "sgcarmart",
            "id": "does-not-exist",
            "reason": "This listing isn't in the dataset.",
            "accident_history": None,
            "service_records": None,
            "num_owners": None,
            "seats": None,
            "car_type": None,
        },
    ]
}


# ---------------------------------------------------------------------------
# Enrichment helper - mirrors what evaluate_recommendations does before
# calling calculate_confidence / calculate_risk / match_preferences.
# ---------------------------------------------------------------------------

def enrich(listing, assessment):
    """Return listing with AI assessment merged in (gaps filled, no overwrite)."""
    return logic.merge_assessment(listing, assessment)


# Pre-enriched records used by the confidence / risk tests.
TOYOTA_FULL = enrich(TOYOTA, AI_RESPONSE["recommended"][0])
HONDA_FULL  = enrich(HONDA,  AI_RESPONSE["recommended"][1])


# ---------------------------------------------------------------------------
# 1. Pre-AI filters
# ---------------------------------------------------------------------------

def test_filters():
    section("Pre-AI filters")

    kept = logic.filter_over_budget([TOYOTA, JUNKER], budget=100_000)
    check(TOYOTA in kept and JUNKER in kept,
          "filter_over_budget: budget filter should keep both (junker is cheap)")

    kept = logic.filter_over_budget([TOYOTA, HONDA], budget=10_000)
    check(kept == [],
          "filter_over_budget: 10k budget should drop 78k and 95k listings")

    unknown_price = {"id": "u", "price": None}
    check(logic.filter_over_budget([unknown_price], 10_000) == [unknown_price],
          "filter_over_budget: unknown price is kept")


# ---------------------------------------------------------------------------
# 2. merge_assessment
# ---------------------------------------------------------------------------

def test_merge_assessment():
    section("merge_assessment")

    listing = dict(TOYOTA)
    listing["owners"] = 2
    assessment = {"owners": 5, "accident_history": True, "seats": 5}
    merged = logic.merge_assessment(listing, assessment)

    check(merged["owners"] == 2,
          "merge_assessment: scraped owners must not be overwritten")
    check(merged["accident_history"] is True,
          "merge_assessment: missing accident_history should be filled")
    check(merged["seats"] == 5,
          "merge_assessment: missing seats should be filled")

    merged = logic.merge_assessment(TOYOTA, {"id": "fake"})
    check(merged["id"] == "abc123",
          "merge_assessment: id must never be overwritten")


# ---------------------------------------------------------------------------
# 3. match_preferences
# ---------------------------------------------------------------------------

def test_match_preferences():
    section("match_preferences")

    result = logic.match_preferences(TOYOTA_FULL, USER_INPUT)

    check(result["match_score"] > 0,
          "match_preferences: score is positive for a good fit")
    check(result["match_band"] in ("Strong match", "Partial match", "Weak match"),
          "match_preferences: band is a known label")
    check(isinstance(result["match_breakdown"], list)
          and len(result["match_breakdown"]) == len(logic.SOFT_CHECKS),
          "match_preferences: one breakdown entry per soft check")

    result = logic.match_preferences(HONDA_FULL, USER_INPUT)
    unknowns = [item for item in result["match_breakdown"] if item["unknown"]]
    check(any(item["factor"] == "Mileage" for item in unknowns),
          "match_preferences: unstated mileage flagged as unknown")


# NEW -----------------------------------------------------------------------
# 3b. Every penalty_* must fire on a mismatched listing.
# ---------------------------------------------------------------------------

def test_penalty_branches():
    section("penalty_* return values on mismatches")

    # Every user preference is deliberately wrong for this listing.
    mismatch_user = {
        "budget": 30_000.0,
        "max_mileage": 20_000,
        "manufacturing_year": "A",       # 2022
        "coe": "A",                       # 7+ years
        "transmission": "B",              # manual
        "seater": "C",                    # 8+
        "fuel_type": "C",                 # electric
        "brand": "ferrari",
        "car_type": ["suv"],
    }
    mismatch_listing = {
        "price": 200_000.0,
        "mileage_km": 300_000.0,
        "reg_date": "01 Jan 2010",
        "coe_left_months": 12,
        "transmission": "Auto",
        "fuel_type": "Petrol",
        "seats": 4,
        "make": "Toyota",
        "car_type": "sedan",
    }
    result = logic.match_preferences(mismatch_listing, mismatch_user)

    fired = {item["factor"] for item in result["match_breakdown"]
             if item["penalty"] > 0}

    check("Budget" in fired,
          "penalty_budget: fires when price > budget")
    check("Coe" in fired,
          "penalty_coe: fires when COE too short")
    check("Mileage" in fired,
          "penalty_mileage: fires when km > max")
    check("Year" in fired,
          "penalty_year: fires when older than minimum year")
    check("Transmission" in fired,
          "penalty_transmission: fires on mismatch")
    check("Car Type" in fired,
          "penalty_car_type: fires on car-type mismatch")
    check("Fuel Type" in fired,
          "penalty_fuel_type: fires on fuel-type mismatch")
    check("Brand" in fired,
          "penalty_brand: fires on brand mismatch")
    check("Seats" in fired,
          "penalty_seats: fires when too few seats")


# ---------------------------------------------------------------------------
# 4. risk + confidence + ranking
# ---------------------------------------------------------------------------

def test_risk():
    section("calculate_risk")

    score, reasons, breakdown = logic.calculate_risk(TOYOTA_FULL, today=TODAY)
    check(0 <= score <= logic.MAX_RISK,
          "calculate_risk: score is within 0..MAX_RISK")
    check(len(breakdown) == len(logic.RISK_CHECKS),
          "calculate_risk: one breakdown entry per risk check")

    bad = dict(TOYOTA_FULL)
    bad.update(accident_history=True, service_records="none",
               mileage_km=500_000.0, owners=10, reg_date="01 Jan 2010")
    bad_score, bad_reasons, _ = logic.calculate_risk(bad, today=TODAY)
    check(bad_score > score,
          "calculate_risk: a bad car scores higher risk than a clean car")
    check(bad_score <= logic.MAX_RISK,
          "calculate_risk: score is capped at MAX_RISK")

    check(logic.classify_risk(10) == "Low",
          "classify_risk: 10 -> Low")
    check(logic.classify_risk(45) == "Medium",
          "classify_risk: 45 -> Medium")
    check(logic.classify_risk(80) == "High",
          "classify_risk: 80 -> High")


# NEW -----------------------------------------------------------------------
# 4b. Individual risk_* branches that the clean/bad fixtures don't cover.
# ---------------------------------------------------------------------------

def test_risk_branches():
    section("risk_* return values on partial/medium cases")

    # Partial service records -> PARTIAL_SERVICE_RISK points.
    partial = dict(TOYOTA_FULL, service_records="partial")
    _, _, breakdown = logic.calculate_risk(partial, today=TODAY)
    by_factor = {item["factor"]: item["points"] for item in breakdown}
    check(by_factor["Service records"] == logic.PARTIAL_SERVICE_RISK,
          f"risk_service_records: partial -> {logic.PARTIAL_SERVICE_RISK}")

    # Medium mileage (15k-20k km/yr) -> MEDIUM_MILEAGE_RISK points.
    medium = dict(TOYOTA_FULL, mileage_km=85_000.0, reg_date="01 Jan 2020")
    _, _, breakdown = logic.calculate_risk(medium, today=TODAY)
    by_factor = {item["factor"]: item["points"] for item in breakdown}
    check(by_factor["Mileage"] == logic.MEDIUM_MILEAGE_RISK,
          f"risk_mileage: medium -> {logic.MEDIUM_MILEAGE_RISK}")

    # Unknown owners (both scraped and AI field null) -> UNKNOWN_OWNERS_RISK.
    unknown_owners = dict(TOYOTA_FULL, owners=None, num_owners=None)
    _, _, breakdown = logic.calculate_risk(unknown_owners, today=TODAY)
    by_factor = {item["factor"]: item["points"] for item in breakdown}
    check(by_factor["Previous owners"] == logic.UNKNOWN_OWNERS_RISK,
          f"risk_owners: unknown -> {logic.UNKNOWN_OWNERS_RISK}")


def test_confidence():
    section("calculate_confidence")

    score, breakdown = logic.calculate_confidence(TOYOTA_FULL)
    check(score == 100,
          "calculate_confidence: fully-enriched listing scores 100")
    check(all(item["verified"] for item in breakdown),
          "calculate_confidence: all weighted fields verified for TOYOTA_FULL")

    # `owners` has an AI fallback (`num_owners`), so we must clear BOTH keys
    # to make `listing_owners()` actually return None.
    sparse = dict(TOYOTA_FULL)
    sparse["mileage_km"] = None
    sparse["owners"] = None
    sparse["num_owners"] = None
    score, _ = logic.calculate_confidence(sparse)
    expected = 100 - logic.CONFIDENCE_WEIGHTS["mileage_km"] \
                   - logic.CONFIDENCE_WEIGHTS["owners"]
    check(score == expected,
          f"calculate_confidence: missing fields subtract their weights "
          f"(expected {expected}, got {score})")


def test_confidence_owners_fallback():
    """
    `calculate_confidence` reads the `owners` field via `listing_owners()`,
    which falls back to `num_owners` when the scraped count is null.
    Clearing only `owners` should therefore NOT lower the score.
    """
    section("calculate_confidence - owners fallback to num_owners")

    with_fallback = dict(TOYOTA_FULL)
    with_fallback["owners"] = None
    with_fallback["num_owners"] = 3
    score_with, _ = logic.calculate_confidence(with_fallback)

    without_fallback = dict(TOYOTA_FULL)
    without_fallback["owners"] = None
    without_fallback["num_owners"] = None
    score_without, _ = logic.calculate_confidence(without_fallback)

    delta = score_with - score_without
    check(delta == logic.CONFIDENCE_WEIGHTS["owners"],
          f"owners fallback: clearing only owners keeps it verified; "
          f"clearing both drops {logic.CONFIDENCE_WEIGHTS['owners']} points "
          f"(observed delta {delta})")


def test_confidence_carousell_asymmetry():
    """
    Carousell listings arrive with car_type=null, and the AI may leave it
    null. This documents the resulting confidence penalty rather than
    letting it show up as a surprise.
    """
    section("calculate_confidence - Carousell car_type asymmetry")

    filled = enrich(FIT_HYBRID, {
        "platform": "carousell", "id": FIT_HYBRID["id"],
        "reason": "...", "accident_history": False,
        "service_records": "full", "num_owners": 1,
        "seats": 5, "car_type": "hatchback",
    })
    filled_score, _ = logic.calculate_confidence(filled)

    unfilled = enrich(FIT_HYBRID, {
        "platform": "carousell", "id": FIT_HYBRID["id"],
        "reason": "...", "accident_history": False,
        "service_records": "full", "num_owners": 1,
        "seats": 5, "car_type": None,
    })
    unfilled_score, _ = logic.calculate_confidence(unfilled)

    delta = filled_score - unfilled_score
    check(delta == logic.CONFIDENCE_WEIGHTS["car_type"],
          f"Carousell: unfilled car_type lowers confidence by exactly "
          f"{logic.CONFIDENCE_WEIGHTS['car_type']} points "
          f"(observed delta {delta})")


# NEW -----------------------------------------------------------------------
# 4c. confidence_band thresholds at the boundary values.
# ---------------------------------------------------------------------------

def test_confidence_band():
    section("confidence_band thresholds")

    check(logic.confidence_band(70) == "High",
          "confidence_band: 70 -> High")
    check(logic.confidence_band(69) == "Medium",
          "confidence_band: 69 -> Medium")
    check(logic.confidence_band(50) == "Medium",
          "confidence_band: 50 -> Medium")
    check(logic.confidence_band(49) == "Low",
          "confidence_band: 49 -> Low")


def test_rank_score():
    section("rank_score")

    final, breakdown = logic.rank_score(match_score=90, risk_score=20, confidence=100)
    check(final > 0,
          "rank_score: final score is positive")
    check(breakdown["confidence_multiplier"] == 1.0,
          "rank_score: confidence 100 -> multiplier 1.0")

    _, breakdown = logic.rank_score(match_score=90, risk_score=20, confidence=0)
    check(breakdown["confidence_multiplier"] == 0.5,
          "rank_score: confidence 0 -> multiplier 0.5")


# NEW -----------------------------------------------------------------------
# 4d. score() convenience wrapper (previously never invoked by any test).
# ---------------------------------------------------------------------------

def test_score_wrapper():
    section("score() convenience wrapper")

    value = logic.score(TOYOTA_FULL, USER_INPUT, today=TODAY)
    check(isinstance(value, (int, float)) and value >= 0,
          "score: returns a non-negative number")


# ---------------------------------------------------------------------------
# 5. evaluate_recommendations (end-to-end for logic_manager)
# ---------------------------------------------------------------------------

def test_evaluate_recommendations():
    section("evaluate_recommendations")

    listings = [TOYOTA, HONDA]
    results = logic.evaluate_recommendations(
        AI_RESPONSE, listings, USER_INPUT, today=TODAY
    )

    check(len(results) == 2,
          "evaluate_recommendations: bogus id dropped, 2 valid remain")

    ids = {r["id"] for r in results}
    check(ids == {"abc123", "def456"},
          "evaluate_recommendations: only the two real listings survive")

    check([r["rank"] for r in results] == [1, 2],
          "evaluate_recommendations: ranks assigned 1..n")

    check(results[0]["rank_score"] >= results[1]["rank_score"],
          "evaluate_recommendations: sorted by rank_score descending")

    for r in results:
        for key in ("match_score", "risk_score", "confidence",
                    "rank_score", "listing", "ai_reason", "insurance"):
            check(key in r, f"evaluate_recommendations: result has '{key}'")

    check(results[0]["ai_reason"].startswith("Fits budget"),
          "evaluate_recommendations: ai_reason is passed through")


# ---------------------------------------------------------------------------
# 6. Insurance
# ---------------------------------------------------------------------------

def test_insurance():
    section("recommend_insurance")

    high = logic.recommend_insurance({"price": 120_000, "coe_left_months": 60})
    check(high["recommended_coverage"] == "comprehensive",
          "insurance: high price -> comprehensive")

    low_short = logic.recommend_insurance({"price": 15_000, "coe_left_months": 12})
    check(low_short["recommended_coverage"] == "third_party_only",
          "insurance: low price + short COE -> third party only")

    middle = logic.recommend_insurance({"price": 50_000, "coe_left_months": 60})
    check(middle["recommended_coverage"] == "third_party_fire_theft",
          "insurance: mid range -> TPFT")

    unknown = logic.recommend_insurance({"price": None, "coe_left_months": None})
    check(unknown["recommended_coverage"] is None,
          "insurance: missing info -> no recommendation")
    check(unknown["premium_status"] == "quote_required",
          "insurance: missing info -> quote required")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def main():
    print("Running logic_manager test suite...")
    test_filters()
    test_merge_assessment()
    test_match_preferences()
    test_penalty_branches()                    # NEW
    test_risk()
    test_risk_branches()                       # NEW
    test_confidence()
    test_confidence_owners_fallback()
    test_confidence_carousell_asymmetry()
    test_confidence_band()                     # NEW
    test_rank_score()
    test_score_wrapper()                       # NEW
    test_evaluate_recommendations()
    test_insurance()

    total = _PASSED + _FAILED
    print(f"\n{'=' * 60}")
    print(f"  {_PASSED} / {total} checks passed")
    if _FAILED:
        print(f"  {_FAILED} FAILED:")
        for msg in _FAILURES:
            print(f"    - {msg}")
        print("=" * 60)
        return 1
    print("  All checks passed.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())