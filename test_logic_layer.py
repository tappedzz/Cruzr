"""
Tests for the logic layer (logic_layer/ + shared/).

Part 1 checks the business rules against fixed expected values. These values
were first proven identical to the Phase 1 procedural code (logic_manager.py)
before that file was deleted, so they also guard against behaviour changes.
Part 2 tests the OOP design itself.

Run:  python -m pytest test_logic_layer.py -v
No network or API key needed.
"""

from datetime import date

import pytest

from logic_layer.confidence_calculator import ConfidenceCalculator
from logic_layer.evaluation import Evaluation
from logic_layer.insurance.insurance_advisor import InsuranceAdvisor
from logic_layer.listing_evaluator import ListingEvaluator
from logic_layer.match.budget_check import BudgetCheck
from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck
from logic_layer.match.preference_matcher import PreferenceMatcher
from logic_layer.rank_calculator import RankCalculator
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.risk.risk_assessor import RiskAssessor
from logic_layer.risk.risk_factor import RiskFactor
from logic_layer.risk.risk_item import RiskItem
from logic_layer.serialisable import Serialisable
from logic_layer.warning_builder import WarningBuilder
from shared.car_listing import CarListing
from shared.user_preferences import UserPreferences

TODAY = date(2026, 11, 8)   # fixed so car-age results don't change over time

# ---------------------------------------------------------------------------
# Sample data (AI-enriched listings + user answers)
# ---------------------------------------------------------------------------

LISTINGS = {
    "clean": {
        "platform": "sgcarmart", "id": "a1", "price": 48_000.0, "mileage_km": 60_000.0,
        "reg_date": "19 Aug 2020", "coe_left_months": 60, "owners": 1,
        "transmission": "Auto", "fuel_type": "Petrol", "make": "Toyota",
        "model": "Corolla Altis", "car_type": "Sedan", "seats": 5,
        "accident_history": False, "service_records": "full",
    },
    "risky": {
        "platform": "sgcarmart", "id": "b2", "price": 15_000.0, "mileage_km": 400_000.0,
        "reg_date": "01 Jan 2012", "coe_left_months": 10, "owners": 4,
        "transmission": "Manual", "fuel_type": "Diesel", "make": "BMW",
        "model": "320i", "car_type": "Coupe", "seats": 4,
        "accident_history": True, "service_records": "none",
    },
    "missing_data": {
        "platform": "carousell", "id": "c3", "price": None, "make": "Honda", "model": "Freed",
    },
    "carousell_style": {
        "platform": "carousell", "id": "d4", "price": 62_000.0, "mileage_km": 16_700.0,
        "reg_date": "23 May 2017", "coe_left_months": 30, "owners": None, "num_owners": 2,
        "transmission": "Automatic", "fuel_type": {"propellant": "Petrol-Electric"},
        "make": "Toyota", "model": "Prius", "car_type": "hatchback", "seats": 5,
        "accident_history": None, "service_records": "partial",
    },
    "medium_mileage": {
        "platform": "sgcarmart", "id": "e5", "price": 75_000.0, "mileage_km": 110_000.0,
        "reg_date": "01 Jan 2020", "coe_left_months": 90, "owners": 3,
        "transmission": "Auto", "fuel_type": "Electric", "make": "Hyundai",
        "model": "Kona", "car_type": "SUV", "seats": 7,
        "accident_history": False, "service_records": None,
    },
    "brand_new": {
        "platform": "sgcarmart", "id": "f6", "price": 130_000.0, "mileage_km": 2_000.0,
        "reg_date": "01 Jun 2026", "coe_left_months": 118, "owners": 1,
        "transmission": "Auto", "fuel_type": "Petrol", "make": "Mazda",
        "model": "CX-5", "car_type": "Sports Car", "seats": 5,
        "accident_history": False, "service_records": "full",
    },
}

USERS = {
    "no_preferences": {},
    "typical": {
        "budget": 50_000.0, "car_type": ["1", "6"], "seater": "A", "transmission": "A",
        "manufacturing_year": "B", "coe": "B", "max_mileage": 80_000,
        "fuel_type": "B", "brand": "toyota",
    },
    "everything_wrong": {
        "budget": 30_000.0, "max_mileage": 20_000, "manufacturing_year": "A", "coe": "A",
        "transmission": "B", "seater": "C", "fuel_type": "C", "brand": "ferrari",
        "car_type": ["suv"],
    },
    "text_answers": {
        "budget": 60_000.0, "car_type": "Sedan, SUV, Sports Car", "seater": "Mid-size (7-seater)",
        "transmission": "Manual transmission", "fuel_type": "Petrol", "coe": "C",
        "manufacturing_year": "D", "max_mileage": 0, "brand": "",
    },
}


def match_new(record, answers):
    return PreferenceMatcher().match(CarListing(record), UserPreferences(answers))


def risk_new(record):
    return RiskAssessor().assess(CarListing(record), TODAY)


def build_evaluation(record, answers, ai_reason, position):
    """Assemble one Evaluation by hand from the individual classes."""
    listing = CarListing(record)
    prefs = UserPreferences(answers)
    match = PreferenceMatcher().match(listing, prefs)
    risk = RiskAssessor().assess(listing, TODAY)
    confidence = ConfidenceCalculator().calculate(listing.to_dict())
    rank_result = RankCalculator().rank(match.score, risk.score, confidence.score,
                                        prefs.risk_tolerance)
    insurance = InsuranceAdvisor().recommend(listing)
    warnings = WarningBuilder().build(match, risk, confidence)
    evaluation = Evaluation(listing, match, risk, confidence, rank_result,
                            insurance, warnings, ai_reason)
    evaluation.set_position(position)
    return evaluation


def ai_pick(listing_id, reason, **assessment):
    """One item of the AI's 'recommended' list."""
    item = {"platform": "sgcarmart", "id": listing_id, "reason": reason,
            "accident_history": None, "service_records": None, "num_owners": None,
            "car_type": None, "seats": None}
    item.update(assessment)
    return item


AI_RESPONSE = {"recommended": [
    ai_pick("a1", "Clean, well-kept sedan"),
    ai_pick("b2", "Cheap but needs work"),
    ai_pick("c3", "Family MPV", accident_history=False, service_records="partial",
            num_owners=2, car_type="mpv", seats=7),          # AI fills the gaps
    ai_pick("d4", "Efficient hybrid"),
    ai_pick("e5", "Roomy electric SUV"),
    ai_pick("f6", "Nearly new"),
    ai_pick("not-a-real-id", "The AI made this one up"),    # must be skipped
]}


def new_results(answers):
    evaluations = ListingEvaluator().evaluate_recommendations(
        AI_RESPONSE, list(LISTINGS.values()), UserPreferences(answers), TODAY)
    return [evaluation.to_dict() for evaluation in evaluations]


# ===========================================================================
# Part 1: business rules (fixed expected values)
# ===========================================================================

# ---- match score ----------------------------------------------------------

@pytest.mark.parametrize("listing_name, user_name, score, band", [
    ("clean", "no_preferences", 100.0, "Strong match"),
    ("clean", "typical", 95.0, "Strong match"),           # only the fuel type differs
    ("clean", "text_answers", 70.0, "Partial match"),
    ("clean", "everything_wrong", 0.0, "Weak match"),
    ("risky", "typical", 12.3, "Weak match"),
    ("risky", "text_answers", 65.0, "Partial match"),
    ("missing_data", "no_preferences", 100.0, "Strong match"),
    ("missing_data", "typical", 80.0, "Partial match"),    # 8 unknown fields, capped at -15
    ("carousell_style", "typical", 66.0, "Partial match"),
    ("medium_mileage", "text_answers", 60.0, "Weak match"),
    ("brand_new", "typical", 55.0, "Weak match"),
])
def test_match_score_and_band(listing_name, user_name, score, band):
    match = match_new(LISTINGS[listing_name], USERS[user_name])
    assert match.score == score
    assert match.band == band


def test_every_mismatch_is_penalised_with_a_reason():
    match = match_new(LISTINGS["risky"], USERS["everything_wrong"])
    penalties = {line["factor"]: line["penalty"] for line in match.to_dict()["match_breakdown"]}
    assert penalties == {"Budget": 0, "Coe": 20, "Mileage": 15, "Year": 10, "Transmission": 0,
                         "Car Type": 10, "Fuel Type": 5, "Brand": 5, "Seats": 20}
    assert match.flags == [
        "COE 6.2 years short of your 7-year minimum",
        "Mileage 400,000 km is 1900% above your 20,000 km maximum",
        "Registered 2012, 10 years older than your 2022 minimum",
        "Car type is coupe, you want suv",
        "Fuel type is diesel, you prefer electric",
        "Brand is bmw, you prefer ferrari",
        "Only 4 seats, you need 8",
    ]


def test_budget_penalty_and_label():
    match = match_new(LISTINGS["medium_mileage"], USERS["text_answers"])
    assert "Well above budget by 25.0% (S$15,000)" in match.flags


def test_unknown_fields_lower_match_without_direct_penalty():
    match = match_new({}, USERS["typical"])   # listing states nothing, user wants everything
    breakdown = match.to_dict()["match_breakdown"]
    unknown_lines = [line for line in breakdown if line["unknown"]]
    assert len(unknown_lines) == 9
    assert all(line["penalty"] == 0 for line in unknown_lines)
    assert all(line["unknown_penalty"] == PenaltyResult.UNKNOWN_PENALTY for line in unknown_lines)
    assert match.score == 100 - PreferenceMatcher.UNKNOWN_PENALTY_MAX   # capped at 15


# ---- risk score -----------------------------------------------------------

@pytest.mark.parametrize("listing_name, score, category, points", [
    ("clean", 9, "Low", {"Accident history": 0, "Service records": 0, "Mileage": 0,
                         "Previous owners": 0, "Car age": 9}),
    ("risky", 100, "High", {"Accident history": 35, "Service records": 20, "Mileage": 20,
                            "Previous owners": 10, "Car age": 15}),     # 105, capped at 100
    ("missing_data", 32.5, "Medium", {"Accident history": 0, "Service records": 10.0,
                                      "Mileage": 10.0, "Previous owners": 5.0, "Car age": 7.5}),
    ("carousell_style", 20.5, "Low", {"Accident history": 0, "Service records": 7, "Mileage": 0,
                                      "Previous owners": 0, "Car age": 13.5}),
    ("medium_mileage", 44.0, "Medium", {"Accident history": 0, "Service records": 10.0,
                                        "Mileage": 15, "Previous owners": 10, "Car age": 9}),
    ("brand_new", 0, "Low", {"Accident history": 0, "Service records": 0, "Mileage": 0,
                             "Previous owners": 0, "Car age": 0}),
])
def test_risk_score_and_breakdown(listing_name, score, category, points):
    risk = risk_new(LISTINGS[listing_name])
    assert risk.score == score
    assert risk.category == category
    assert {item["factor"]: item["points"] for item in risk.to_dict()["risk_breakdown"]} == points


def test_risk_reasons_explain_each_point():
    assert risk_new(LISTINGS["risky"]).reasons == [
        "Accident history (+35)",
        "No servicing records (+20)",
        "Very high mileage, about 26,931 km per year (+20)",
        "4 previous owners (+10)",
        "Car is 14 years old (+15)",
    ]


@pytest.mark.parametrize("score, category", [
    (0, "Low"), (29, "Low"), (30, "Medium"), (59, "Medium"), (60, "High"), (100, "High"),
])
def test_risk_category_boundaries(score, category):
    assert RiskAssessment([RiskItem("Test", score, "test", False)]).category == category


# ---- budget filter (before the AI call) -----------------------------------

@pytest.mark.parametrize("budget, kept_ids", [
    (None, ["a1", "b2", "c3", "d4", "e5", "f6"]),        # no budget: keep everything
    (0, ["a1", "b2", "c3", "d4", "e5", "f6"]),
    (40_000.0, ["a1", "b2", "c3"]),                       # c3 has no price, so it's kept
    (50_000.0, ["a1", "b2", "c3", "d4"]),                 # up to 25% over is allowed
    (100_000.0, ["a1", "b2", "c3", "d4", "e5"]),
])
def test_filter_over_budget(budget, kept_ids):
    listings = [CarListing(record) for record in LISTINGS.values()]
    assert [listing.id for listing in BudgetCheck.filter_over_budget(listings, budget)] == kept_ids


# ---- shared data classes --------------------------------------------------

def test_car_listing_is_serialisable_and_returns_a_copy():
    record = LISTINGS["clean"]
    listing = CarListing(record)
    assert isinstance(listing, Serialisable)
    data = listing.to_dict()
    assert data == record
    data["price"] = 1                         # changing the copy...
    assert listing.price == record["price"]   # ...doesn't change the listing


def test_merge_assessment_fills_gaps_only():
    assessment = {"id": "ignored", "platform": "carousell", "accident_history": False,
                  "service_records": "partial", "num_owners": 3, "car_type": "mpv",
                  "seats": 7, "reason": "Good family car"}
    merged = CarListing(LISTINGS["missing_data"]).merge_assessment(assessment)
    assert merged.to_dict() == {
        "platform": "carousell", "id": "c3",      # id is never overwritten
        "price": None, "make": "Honda", "model": "Freed",
        "accident_history": False, "service_records": "partial", "num_owners": 3,
        "car_type": "mpv", "seats": 7, "reason": "Good family car",
    }
    assert merged.owners == 3                     # falls back to the AI's num_owners


@pytest.mark.parametrize("listing_name", LISTINGS)
def test_coe_left_months(listing_name):
    record = LISTINGS[listing_name]
    assert CarListing(record).coe_left_months == record.get("coe_left_months")


@pytest.mark.parametrize("answer, expected", [
    ("A", "low"), ("B", "moderate"), ("C", "high"), ("D", None), (None, None), ("", None),
    ("Low risk tolerance (prefer cars with no known issues)", "low"),
    ("High risk tolerance (willing to consider cars with potential issues)", "high"),
])
def test_risk_tolerance(answer, expected):
    answers = {} if answer is None else {"risk_tolerance": answer}
    assert UserPreferences(answers).risk_tolerance == expected


# ---- rank score -----------------------------------------------------------

@pytest.mark.parametrize("risk_tolerance, expected", [
    ("low", {"match_contribution": 34.0, "risk_contribution": 46.5, "base_score": 80.5,
             "confidence_multiplier": 0.95, "final_score": 76.5}),
    ("moderate", {"match_contribution": 51.0, "risk_contribution": 31.0, "base_score": 82.0,
                  "confidence_multiplier": 0.95, "final_score": 77.9}),
    ("high", {"match_contribution": 63.8, "risk_contribution": 19.4, "base_score": 83.1,
              "confidence_multiplier": 0.95, "final_score": 79.0}),
    (None, {"match_contribution": 51.0, "risk_contribution": 31.0, "base_score": 82.0,
            "confidence_multiplier": 0.95, "final_score": 77.9}),   # same as moderate
])
def test_rank_weights_follow_risk_tolerance(risk_tolerance, expected):
    # match 85, risk 22.5, confidence 90
    assert RankCalculator().rank(85.0, 22.5, 90, risk_tolerance).to_dict() == expected


def test_low_risk_tolerance_prefers_the_safer_car():
    """Same two cars, opposite winners depending on the user's risk tolerance."""
    ranker = RankCalculator()
    good_fit_risky = (95, 60, 100)    # match, risk, confidence
    poor_fit_safe = (70, 5, 100)
    low = [ranker.rank(*car, "low").final_score for car in (good_fit_risky, poor_fit_safe)]
    high = [ranker.rank(*car, "high").final_score for car in (good_fit_risky, poor_fit_safe)]
    assert low[1] > low[0]     # cautious user: safe car ranks higher
    assert high[0] > high[1]   # risk-tolerant user: better fit ranks higher


# ---- one full evaluation --------------------------------------------------

@pytest.mark.parametrize("listing_name, coverage, confidence, risk_label, warnings", [
    ("clean", "third_party_fire_theft", 100, "Low risk, high confidence",
     ["Car is 6 years old (+9)"]),
    ("risky", "third_party_only", 100, "High risk, high confidence",
     ["Accident history (+35)", "No servicing records (+20)",
      "Very high mileage, about 26,931 km per year (+20)", "4 previous owners (+10)",
      "Car is 14 years old (+15)"]),
    ("missing_data", None, 0, "Medium risk, low confidence",
     ["Service records not stated (+10.0)", "Mileage not stated (+10.0)",
      "Owner count not stated (+5.0)", "Registration date not stated (+7.5)",
      "Low confidence: key data missing"]),
    ("carousell_style", "third_party_fire_theft", 85, "Low risk, high confidence",
     ["Only partial servicing records (+7)", "Car is 9 years old (+13.5)"]),
    ("medium_mileage", "third_party_fire_theft", 85, "Medium risk, high confidence",
     ["Service records not stated (+10.0)",
      "Above-average mileage, about 16,052 km per year (+15)",
      "3 previous owners (+10)", "Car is 6 years old (+9)"]),
    ("brand_new", "comprehensive", 100, "Low risk, high confidence", []),
])
def test_evaluation_summary(listing_name, coverage, confidence, risk_label, warnings):
    result = build_evaluation(LISTINGS[listing_name], {}, "Good match", 1).to_dict()
    assert result["insurance"]["recommended_coverage"] == coverage
    assert result["confidence"] == confidence
    assert result["risk_label"] == risk_label
    assert result["warnings"] == warnings


def test_evaluation_dict_has_every_key_io_reads():
    result = build_evaluation(LISTINGS["clean"], USERS["typical"], "Good match", 1).to_dict()
    assert set(result) == {
        "platform", "id", "title", "url", "price",
        "match_score", "match_band", "match_flags", "match_breakdown",
        "risk_score", "risk_category", "risk_reasons", "risk_breakdown",
        "confidence", "confidence_band", "confidence_breakdown",
        "risk_label", "warnings", "rank_score", "rank_breakdown", "route",
        "insurance", "listing", "ai_reason", "rank",
    }
    assert set(result["insurance"]) == {"recommended_coverage", "reason", "alternatives",
                                        "premium_estimate_sgd", "premium_status"}
    assert result["rank"] == 1 and result["ai_reason"] == "Good match"
    assert result["route"] == result["match_band"] == "Strong match"


# ---- whole pipeline -------------------------------------------------------

@pytest.mark.parametrize("user_name, tolerance, expected", [
    ("typical", None, [("a1", 93.4), ("f6", 73.0), ("d4", 66.0), ("c3", 57.8), ("e5", 42.9)]),
    ("typical", "A", [("a1", 92.6), ("f6", 82.0), ("d4", 68.5), ("c3", 58.6), ("e5", 45.9)]),
    ("typical", "C", [("a1", 94.0), ("f6", 66.2), ("d4", 64.2), ("c3", 57.1), ("e5", 40.7)]),
    ("no_preferences", None, [("f6", 100.0), ("a1", 96.4), ("d4", 84.9), ("e5", 76.2), ("c3", 72.2)]),
    ("no_preferences", "A", [("f6", 100.0), ("a1", 94.6), ("d4", 81.1), ("c3", 68.2), ("e5", 68.1)]),
    ("no_preferences", "C", [("f6", 100.0), ("a1", 97.8), ("d4", 87.8), ("e5", 82.3), ("c3", 75.1)]),
])
def test_pipeline_ranking(user_name, tolerance, expected):
    answers = dict(USERS[user_name])
    if tolerance:
        answers["risk_tolerance"] = tolerance
    assert [(r["id"], r["rank_score"]) for r in new_results(answers)] == expected


def test_only_top_five_are_kept_and_numbered():
    results = new_results(USERS["typical"])
    assert len(results) == ListingEvaluator.MAX_RESULTS == 5
    assert [r["rank"] for r in results] == [1, 2, 3, 4, 5]
    scores = [r["rank_score"] for r in results]
    assert scores == sorted(scores, reverse=True)       # best first
    assert all(r["id"] != "not-a-real-id" for r in results)


def test_ai_assessment_fills_missing_listing_data():
    evaluations = ListingEvaluator().evaluate_recommendations(
        {"recommended": [AI_RESPONSE["recommended"][2]]},   # just the "c3" pick
        list(LISTINGS.values()), UserPreferences({}), TODAY)
    listing = evaluations[0].to_dict()["listing"]
    assert listing["seats"] == 7 and listing["car_type"] == "mpv"
    assert listing["id"] == "c3"                              # id never overwritten


# ===========================================================================
# Part 2: OOP design
# ===========================================================================

@pytest.mark.parametrize("create", [
    lambda: PreferenceCheck("x", "y"),
    lambda: RiskFactor("x"),
    lambda: Serialisable(),
])
def test_abstract_classes_cannot_be_created(create):
    with pytest.raises(TypeError):
        create()


def test_results_implement_serialisable():
    match = match_new(LISTINGS["clean"], USERS["typical"])
    risk = risk_new(LISTINGS["clean"])
    for result in [match, risk]:
        assert isinstance(result, Serialisable)
        assert isinstance(result.to_dict(), dict)


def test_scores_are_read_only():
    match = match_new(LISTINGS["clean"], USERS["typical"])
    risk = risk_new(LISTINGS["clean"])
    with pytest.raises(AttributeError):
        match.score = 100
    with pytest.raises(AttributeError):
        risk.score = 0


def test_every_check_handles_missing_data():
    """Liskov: every PreferenceCheck can stand in for another and never crashes on gaps."""
    empty = CarListing({})
    prefs = UserPreferences(USERS["typical"])
    for check in PreferenceMatcher.default_checks():
        result = check.check(empty, prefs)
        assert isinstance(result, PenaltyResult)
        assert result.penalty == 0
        assert result.is_unknown


def test_every_risk_factor_handles_missing_data():
    """Liskov: every RiskFactor returns a RiskItem, even for an empty listing."""
    for factor in RiskAssessor.default_factors():
        assert isinstance(factor.assess(CarListing({}), TODAY), RiskItem)


class FloodDamageRisk(RiskFactor):
    """A brand-new rule, used to show Open/Closed."""

    def assess(self, listing, today=None):
        return self._item(50, "Flood damage")


def test_new_risk_rule_needs_no_change_to_assessor():
    """Open/Closed: add a rule by passing a new subclass in, RiskAssessor is unchanged."""
    listing = CarListing(LISTINGS["clean"])
    base = RiskAssessor().assess(listing, TODAY)
    extended = RiskAssessor(RiskAssessor.default_factors() + [FloodDamageRisk("Flood damage")])
    result = extended.assess(listing, TODAY)
    assert result.score == min(base.score + 50, RiskAssessment.MAX_RISK)
    assert "Flood damage (+50)" in result.reasons


def test_matcher_uses_only_the_checks_it_is_given():
    """Aggregation: the matcher runs whatever checks are passed in."""
    matcher = PreferenceMatcher([BudgetCheck("Budget", "price")])
    result = matcher.match(CarListing(LISTINGS["risky"]), UserPreferences(USERS["typical"]))
    assert [line["factor"] for line in result.to_dict()["match_breakdown"]] == ["Budget"]


def test_evaluation_keeps_its_parts_private():
    evaluation = build_evaluation(LISTINGS["clean"], USERS["typical"], "Good match", 1)
    for name in ["listing", "match", "risk", "confidence", "rank_result", "position"]:
        assert not hasattr(evaluation, name)
    assert evaluation.rank_score == evaluation.to_dict()["rank_score"]


def test_evaluator_builds_its_own_parts():
    """Composition: no parts are passed in; ListingEvaluator creates and owns them."""
    evaluator = ListingEvaluator()
    for part in ["matcher", "risk_assessor", "confidence", "ranker", "insurance", "warnings"]:
        assert not hasattr(evaluator, part)   # private, not reachable from outside
    with pytest.raises(TypeError):
        ListingEvaluator(PreferenceMatcher())  # it doesn't accept parts