"""
Tests for the OOP match score and risk score classes (logic_layer/ + shared/).

Part 1 proves the refactor didn't change behaviour: every new class is run on
the same inputs as the Phase 1 functions in logic_manager.py and must give
exactly the same output.
Part 2 tests the OOP design itself (abstract classes, interface, polymorphism,
Open/Closed, Liskov substitution, encapsulation).

Run:  python -m pytest test_logic_layer.py -v
No network or API key needed.
"""

from datetime import date

import pytest

import logic_manager as logic   # Phase 1 code, only used to compare results
from logic_layer.match.budget_check import BudgetCheck
from logic_layer.rank_calculator import RankCalculator
from logic_layer.confidence_calculator import ConfidenceCalculator
from logic_layer.evaluation import Evaluation
from logic_layer.insurance.insurance_advisor import InsuranceAdvisor
from logic_layer.warning_builder import WarningBuilder
from logic_layer.listing_evaluator import ListingEvaluator
from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck
from logic_layer.match.preference_matcher import PreferenceMatcher
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.risk.risk_assessor import RiskAssessor
from logic_layer.risk.risk_factor import RiskFactor
from logic_layer.risk.risk_item import RiskItem
from logic_layer.serialisable import Serialisable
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


# ---------------------------------------------------------------------------
# Part 1: same results as Phase 1
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("listing_name", LISTINGS)
@pytest.mark.parametrize("user_name", USERS)
def test_match_score_same_as_phase1(listing_name, user_name):
    record, answers = LISTINGS[listing_name], USERS[user_name]
    old = logic.match_preferences(record, answers)
    new = match_new(record, answers).to_dict()
    assert new == old


@pytest.mark.parametrize("listing_name", LISTINGS)
def test_risk_score_same_as_phase1(listing_name):
    record = LISTINGS[listing_name]
    old_score, old_reasons, old_breakdown = logic.calculate_risk(record, today=TODAY)
    new = risk_new(record).to_dict()
    assert new["risk_score"] == old_score
    assert new["risk_reasons"] == old_reasons
    assert new["risk_breakdown"] == old_breakdown
    assert new["risk_category"] == logic.classify_risk(old_score)


@pytest.mark.parametrize("score", [0, 29, 30, 59, 60, 100])
def test_risk_category_boundaries_same_as_phase1(score):
    assessment = RiskAssessment([RiskItem("Test", score, "test", False)])
    assert assessment.category == logic.classify_risk(score)


@pytest.mark.parametrize("budget", [None, 0, 40_000.0, 50_000.0, 100_000.0])
def test_filter_over_budget_same_as_phase1(budget):
    records = list(LISTINGS.values())
    old_ids = [r["id"] for r in logic.filter_over_budget(records, budget)]
    new_ids = [l.id for l in BudgetCheck.filter_over_budget([CarListing(r) for r in records], budget)]
    assert new_ids == old_ids


def test_merge_assessment_same_as_phase1():
    listing = LISTINGS["missing_data"]
    assessment = {"id": "ignored", "platform": "carousell", "accident_history": False,
                  "service_records": "partial", "num_owners": 3, "car_type": "mpv",
                  "seats": 7, "reason": "Good family car"}
    old = logic.merge_assessment(listing, assessment)
    new = CarListing(listing).merge_assessment(assessment)
    assert new.id == old["id"] == "c3"            # id is never overwritten
    assert new.seats == old["seats"] == 7
    assert new.car_type == old["car_type"]
    assert new.owners == 3                         # falls back to the AI's num_owners
    assert new.service_records == old["service_records"]
    assert new.accident_history is old["accident_history"]


# ---------------------------------------------------------------------------
# Part 2: OOP design
# ---------------------------------------------------------------------------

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


def test_unknown_fields_lower_match_without_direct_penalty():
    match = match_new({}, USERS["typical"])   # listing states nothing, user wants everything
    breakdown = match.to_dict()["match_breakdown"]
    unknown_lines = [line for line in breakdown if line["unknown"]]
    assert len(unknown_lines) == 9
    assert all(line["penalty"] == 0 for line in unknown_lines)
    assert all(line["unknown_penalty"] == PenaltyResult.UNKNOWN_PENALTY for line in unknown_lines)
    assert match.score == 100 - PreferenceMatcher.UNKNOWN_PENALTY_MAX   # capped at 15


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



# ---------------------------------------------------------------------------
# Step 1 additions: CarListing.to_dict / coe_left_months, UserPreferences.risk_tolerance
# ---------------------------------------------------------------------------

def test_car_listing_is_serialisable_and_returns_a_copy():
    record = LISTINGS["clean"]
    listing = CarListing(record)
    assert isinstance(listing, Serialisable)
    data = listing.to_dict()
    assert data == record
    data["price"] = 1                      # changing the copy...
    assert listing.price == record["price"]   # ...doesn't change the listing


def test_merged_listing_same_as_phase1():
    listing = LISTINGS["missing_data"]
    assessment = {"id": "ignored", "platform": "carousell", "accident_history": False,
                  "service_records": "partial", "num_owners": 3, "car_type": "mpv",
                  "seats": 7, "reason": "Good family car"}
    old = logic.merge_assessment(listing, assessment)
    new = CarListing(listing).merge_assessment(assessment)
    assert new.to_dict() == old


@pytest.mark.parametrize("listing_name", LISTINGS)
def test_coe_left_months(listing_name):
    record = LISTINGS[listing_name]
    assert CarListing(record).coe_left_months == record.get("coe_left_months")


@pytest.mark.parametrize("answer", [
    "A", "B", "C", "D", None, "",
    "Low risk tolerance (prefer cars with no known issues)",
    "High risk tolerance (willing to consider cars with potential issues)",
])
def test_risk_tolerance_same_as_phase1(answer):
    answers = {} if answer is None else {"risk_tolerance": answer}
    expected = logic._answer_value(answers, "risk_tolerance")
    assert UserPreferences(answers).risk_tolerance == expected



# ---------------------------------------------------------------------------
# Step 2 additions: RankCalculator with risk tolerance
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tolerance_answer", ["A", "B", "C", "D", None])
@pytest.mark.parametrize("match_score, risk_score, confidence", [
    (100, 0, 100), (85.0, 22.5, 90), (62.5, 70, 45), (0, 100, 0), (91.3, 37.5, 75),
])
def test_rank_same_as_phase1(tolerance_answer, match_score, risk_score, confidence):
    answers = {} if tolerance_answer is None else {"risk_tolerance": tolerance_answer}
    old_final, old_breakdown = logic.rank_score(match_score, risk_score, confidence, answers)
    new = RankCalculator().rank(match_score, risk_score, confidence,
                                UserPreferences(answers).risk_tolerance)
    assert new.final_score == old_final
    assert new.to_dict() == old_breakdown


def test_low_risk_tolerance_prefers_the_safer_car():
    """Same two cars, opposite winners depending on the user's risk tolerance."""
    ranker = RankCalculator()
    good_fit_risky = (95, 60, 100)    # match, risk, confidence
    poor_fit_safe = (70, 5, 100)
    low = [ranker.rank(*car, "low").final_score for car in (good_fit_risky, poor_fit_safe)]
    high = [ranker.rank(*car, "high").final_score for car in (good_fit_risky, poor_fit_safe)]
    assert low[1] > low[0]     # cautious user: safe car ranks higher
    assert high[0] > high[1]   # risk-tolerant user: better fit ranks higher



# ---------------------------------------------------------------------------
# Step 3 additions: Evaluation outputs the same flat dict as Phase 1
# ---------------------------------------------------------------------------

def build_evaluation(record, answers, ai_reason, position):
    """Assemble one Evaluation by hand from the new classes."""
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


@pytest.mark.parametrize("tolerance", ["A", "B", "C", None])
@pytest.mark.parametrize("user_name", USERS)
@pytest.mark.parametrize("listing_name", LISTINGS)
def test_evaluation_dict_same_as_phase1(listing_name, user_name, tolerance):
    record = LISTINGS[listing_name]
    answers = dict(USERS[user_name])
    if tolerance:
        answers["risk_tolerance"] = tolerance

    old = logic.evaluate(record, answers, TODAY)
    old["insurance"] = logic.recommend_insurance(record)
    old["insurance"]["reason"] = [reason.replace(" You would bear the cost of damage to your own car.", "")
                                  for reason in old["insurance"]["reason"]]
    old["listing"] = dict(record)
    old["ai_reason"] = "Good match"
    old["rank"] = 1

    new = build_evaluation(record, answers, "Good match", 1).to_dict()
    assert new == old


def test_evaluation_keeps_its_parts_private():
    evaluation = build_evaluation(LISTINGS["clean"], USERS["typical"], "Good match", 1)
    for name in ["listing", "match", "risk", "confidence", "rank_result", "position"]:
        assert not hasattr(evaluation, name)
    assert evaluation.rank_score == evaluation.to_dict()["rank_score"]



# ---------------------------------------------------------------------------
# Step 4 additions: ListingEvaluator (the whole pipeline)
# ---------------------------------------------------------------------------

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


def phase1_results(answers):
    old = logic.evaluate_recommendations(AI_RESPONSE, list(LISTINGS.values()), answers, TODAY)
    for result in old:   # TT shortened this insurance message on purpose
        result["insurance"]["reason"] = [
            reason.replace(" You would bear the cost of damage to your own car.", "")
            for reason in result["insurance"]["reason"]]
    return old


def new_results(answers):
    evaluations = ListingEvaluator().evaluate_recommendations(
        AI_RESPONSE, list(LISTINGS.values()), UserPreferences(answers), TODAY)
    return [evaluation.to_dict() for evaluation in evaluations]


@pytest.mark.parametrize("tolerance", ["A", "B", "C", None])
@pytest.mark.parametrize("user_name", USERS)
def test_whole_pipeline_same_as_phase1(user_name, tolerance):
    answers = dict(USERS[user_name])
    if tolerance:
        answers["risk_tolerance"] = tolerance
    assert new_results(answers) == phase1_results(answers)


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


def test_evaluator_builds_its_own_parts():
    """Composition: no parts are passed in; ListingEvaluator creates and owns them."""
    evaluator = ListingEvaluator()
    for part in ["matcher", "risk_assessor", "confidence", "ranker", "insurance", "warnings"]:
        assert not hasattr(evaluator, part)   # private, not reachable from outside
    with pytest.raises(TypeError):
        ListingEvaluator(PreferenceMatcher())  # it doesn't accept parts