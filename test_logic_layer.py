"""
Tests for the logic layer (logic_layer/ + shared/).
Part 2: OOP Design Principles & Architecture.

Run:  python -m pytest test_logic_layer.py -v
No network or API key needed.
"""

from datetime import date
from unittest.mock import MagicMock

import pytest

from logic_layer.confidence_calculator import ConfidenceCalculator
from logic_layer.evaluation import Evaluation
from logic_layer.insurance.insurance_advisor import InsuranceAdvisor
from logic_layer.insurance.insurance_rule import InsuranceRule
from logic_layer.insurance.insurance_recommendation import InsuranceRecommendation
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

TODAY = date(2026, 11, 8)

SAMPLE_LISTING = {
    "platform": "sgcarmart", "id": "a1", "price": 48_000.0, "mileage_km": 60_000.0,
    "reg_date": "19 Aug 2020", "coe_left_months": 60, "owners": 1,
    "transmission": "Auto", "fuel_type": "Petrol", "make": "Toyota",
    "model": "Corolla Altis", "car_type": "Sedan", "seats": 5,
    "accident_history": False, "service_records": "full",
}


# ===========================================================================
# Abstract Classes & Interfaces
# ===========================================================================

@pytest.mark.parametrize("create", [
    lambda: PreferenceCheck("x", "y"),
    lambda: RiskFactor("x"),
    lambda: Serialisable(),
    lambda: InsuranceRule(),
])
def test_abstract_classes_cannot_be_created(create):
    """Ensure ABCs cannot be instantiated."""
    with pytest.raises(TypeError):
        create()


def test_insurance_recommendation_implements_serialisable():
    rec = InsuranceRecommendation("comprehensive", ["reason"], [], None, "quote_required")
    assert isinstance(rec, Serialisable)
    assert isinstance(rec.to_dict(), dict)


def test_all_result_objects_are_serialisable():
    """MatchResult, RiskAssessment, ConfidenceResult, RankResult, and InsuranceRecommendation
    all implement the Serialisable interface."""
    listing = CarListing(SAMPLE_LISTING)
    prefs = UserPreferences({})
    match = PreferenceMatcher().match(listing, prefs)
    risk = RiskAssessor().assess(listing, TODAY)
    conf = ConfidenceCalculator().calculate(listing.to_dict())
    rank = RankCalculator().rank(match.score, risk.score, conf.score, prefs.risk_tolerance)
    insurance = InsuranceAdvisor().recommend(listing)

    for obj in [match, risk, conf, rank, insurance]:
        assert isinstance(obj, Serialisable)
        assert isinstance(obj.to_dict(), dict)


def test_evaluation_implements_serialisable():
    listing = CarListing(SAMPLE_LISTING)
    prefs = UserPreferences({})
    match = PreferenceMatcher().match(listing, prefs)
    risk = RiskAssessor().assess(listing, TODAY)
    conf = ConfidenceCalculator().calculate(listing.to_dict())
    rank = RankCalculator().rank(match.score, risk.score, conf.score, prefs.risk_tolerance)
    insurance = InsuranceAdvisor().recommend(listing)
    warnings = WarningBuilder().build(match, risk, conf)

    evaluation = Evaluation(listing, match, risk, conf, rank, insurance, warnings, "good")
    assert isinstance(evaluation, Serialisable)
    assert isinstance(evaluation.to_dict(), dict)


# ===========================================================================
# Encapsulation & Read-Only Properties
# ===========================================================================

def test_scores_are_read_only():
    match = PreferenceMatcher().match(CarListing(SAMPLE_LISTING), UserPreferences({}))
    risk = RiskAssessor().assess(CarListing(SAMPLE_LISTING), TODAY)
    with pytest.raises(AttributeError):
        match.score = 100
    with pytest.raises(AttributeError):
        risk.score = 0


def test_evaluation_read_only_properties():
    listing = CarListing(SAMPLE_LISTING)
    prefs = UserPreferences({})
    match = PreferenceMatcher().match(listing, prefs)
    risk = RiskAssessor().assess(listing, TODAY)
    conf = ConfidenceCalculator().calculate(listing.to_dict())
    rank = RankCalculator().rank(match.score, risk.score, conf.score, prefs.risk_tolerance)
    insurance = InsuranceAdvisor().recommend(listing)
    warnings = WarningBuilder().build(match, risk, conf)

    evaluation = Evaluation(listing, match, risk, conf, rank, insurance, warnings, "good")

    with pytest.raises(AttributeError):
        evaluation.route = "something"
    with pytest.raises(AttributeError):
        evaluation.risk_label = "something"
    with pytest.raises(AttributeError):
        evaluation.rank_score = 0


def test_evaluation_keeps_its_parts_private():
    """Uses name mangling (__attribute) so external code cannot touch internals."""
    evaluation = ListingEvaluator().evaluate(
        CarListing(SAMPLE_LISTING), UserPreferences({}), TODAY
    )
    for name in ["listing", "match", "risk", "confidence", "rank_result",
                 "insurance", "warnings", "ai_reason", "position"]:
        assert not hasattr(evaluation, name)


def test_evaluator_builds_its_own_parts():
    """Composition: no parts are passed in; ListingEvaluator creates and owns them."""
    evaluator = ListingEvaluator()
    for part in ["matcher", "risk_assessor", "confidence", "ranker", "insurance", "warnings"]:
        assert not hasattr(evaluator, part)

    with pytest.raises(TypeError):
        ListingEvaluator(PreferenceMatcher())  # it doesn't accept parts


# ===========================================================================
# Polymorphism & Liskov Substitution Principle (LSP)
# ===========================================================================

class MockInsuranceRule(InsuranceRule):
    """A custom rule to prove LSP: any InsuranceRule subclass works."""
    def applies(self, listing):
        return True
    def recommend(self, listing):
        return InsuranceRecommendation("mock", ["mock reason"], [], None, "quote_required")


def test_insurance_advisor_accepts_any_rule_subclass():
    """LSP: InsuranceAdvisor can use any subclass of InsuranceRule."""
    advisor = InsuranceAdvisor([MockInsuranceRule()])
    result = advisor.recommend(CarListing(SAMPLE_LISTING))
    assert result.coverage == "mock"


def test_every_check_handles_missing_data():
    """LSP: every PreferenceCheck returns a valid PenaltyResult for an empty listing
    (no crashes, zero penalty)."""
    empty = CarListing({})
    prefs = UserPreferences({"budget": 50000})
    for check in PreferenceMatcher.default_checks():
        result = check.check(empty, prefs)
        assert isinstance(result, PenaltyResult)
        assert result.penalty == 0
        # Either the user has no preference, OR the data is unknown. Both are safe.
        assert result.is_unknown or result.factor


def test_every_risk_factor_handles_missing_data():
    """LSP: every RiskFactor returns a RiskItem, even for an empty listing."""
    for factor in RiskAssessor.default_factors():
        assert isinstance(factor.assess(CarListing({}), TODAY), RiskItem)


# ===========================================================================
# Open/Closed Principle (OCP)
# ===========================================================================

class CustomInsuranceRule(InsuranceRule):
    """A brand-new rule used to prove OCP — no changes to InsuranceAdvisor needed."""
    def applies(self, listing):
        return True
    def recommend(self, listing):
        return InsuranceRecommendation("custom", ["custom reason"], [], None, "quote_required")


def test_new_insurance_rule_needs_no_change_to_advisor():
    """OCP: Add a new rule by passing it in; InsuranceAdvisor is unchanged."""
    advisor = InsuranceAdvisor([CustomInsuranceRule()])
    result = advisor.recommend(CarListing(SAMPLE_LISTING))
    assert result.coverage == "custom"


class FloodDamageRisk(RiskFactor):
    """A brand-new rule, used to show Open/Closed."""
    def assess(self, listing, today=None):
        return self._item(50, "Flood damage")


def test_new_risk_rule_needs_no_change_to_assessor():
    """OCP: Add a rule by passing a new subclass in; RiskAssessor is unchanged."""
    listing = CarListing(SAMPLE_LISTING)
    base = RiskAssessor().assess(listing, TODAY)
    extended = RiskAssessor(RiskAssessor.default_factors() + [FloodDamageRisk("Flood damage")])
    result = extended.assess(listing, TODAY)
    assert result.score == min(base.score + 50, RiskAssessment.MAX_RISK)
    assert "Flood damage (+50)" in result.reasons


def test_matcher_uses_only_the_checks_it_is_given():
    """Aggregation: the matcher runs whatever checks are passed in."""
    matcher = PreferenceMatcher([BudgetCheck("Budget", "price")])
    result = matcher.match(CarListing(SAMPLE_LISTING), UserPreferences({"budget": 50000}))
    assert [line["factor"] for line in result.to_dict()["match_breakdown"]] == ["Budget"]


# ===========================================================================
# Single Responsibility Principle (SRP)
# ===========================================================================

def test_confidence_calculator_standalone():
    """SRP: Calculator can be tested independently without an entire Evaluation."""
    calc = ConfidenceCalculator()
    full_dict = {k: "x" for k in [
        "accident_history", "service_records", "coe_left_months",
        "mileage_km", "reg_date", "owners", "price", "transmission",
        "fuel_type", "seats", "car_type"
    ]}
    result = calc.calculate(full_dict)
    assert result.score == 100
    assert result.band == "High"


def test_rank_calculator_standalone():
    """SRP: RankCalculator math can be tested independently."""
    calc = RankCalculator()
    result = calc.rank(100.0, 0, 100, "moderate")
    assert result.final_score == 100.0


def test_warning_builder_standalone():
    """SRP: WarningBuilder can be tested with mocks, proving it only handles mapping."""
    builder = WarningBuilder()
    match = MagicMock()
    match.flags = ["Transmission is manual"]
    risk = MagicMock()
    risk.reasons = ["High mileage"]
    confidence = MagicMock()
    confidence.score = 80

    warnings = builder.build(match, risk, confidence)
    assert "Transmission mismatch" in warnings
    assert "High mileage" in warnings


# ===========================================================================
# Composition & Integration (ListingEvaluator)
# ===========================================================================

def test_insurance_advisor_default_rules_are_rules():
    """Ensure the advisor correctly loads its strategy subclasses."""
    for rule in InsuranceAdvisor.default_rules():
        assert isinstance(rule, InsuranceRule)


def test_listing_evaluator_composition():
    """Verifies the ListingEvaluator orchestrates all components correctly.
    Evaluation.to_dict() is FLATTENED to match IO layer expectations."""
    evaluator = ListingEvaluator()
    listing = CarListing(SAMPLE_LISTING)
    prefs = UserPreferences({})

    evaluation = evaluator.evaluate(listing, prefs, TODAY)
    result_dict = evaluation.to_dict()

    # Top-level object
    assert isinstance(evaluation, Evaluation)

    # Match section (flattened)
    assert isinstance(result_dict["match_score"], (int, float))
    assert isinstance(result_dict["match_band"], str)
    assert isinstance(result_dict["match_breakdown"], list)

    # Risk section (flattened)
    assert isinstance(result_dict["risk_score"], (int, float))
    assert isinstance(result_dict["risk_category"], str)
    assert isinstance(result_dict["risk_reasons"], list)
    assert isinstance(result_dict["risk_breakdown"], list)

    # Confidence section
    assert isinstance(result_dict["confidence"], int)
    assert isinstance(result_dict["confidence_band"], str)
    assert isinstance(result_dict["confidence_breakdown"], list)

    # Rank & insurance
    assert isinstance(result_dict["rank_score"], float)
    assert isinstance(result_dict["rank_breakdown"], dict)
    assert isinstance(result_dict["insurance"], dict)

    # Metadata
    assert isinstance(result_dict["warnings"], list)
    assert isinstance(result_dict["route"], str)
    assert isinstance(result_dict["risk_label"], str)

    assert ListingEvaluator.MAX_RESULTS == 5

# ===========================================================================
# Business Rules, Scoring & Routing Behaviour
# ===========================================================================

def test_confidence_calculator_penalises_missing_data():
    """Business rule: missing data should lower confidence and band."""
    calc = ConfidenceCalculator()
    # Missing accident_history (-15) and price (-5)
    partial_dict = {
        "service_records": "full", "coe_left_months": 60, "mileage_km": 50000,
        "reg_date": "28 Jul 2020", "owners": 1, "transmission": "auto",
        "fuel_type": "petrol", "seats": 5, "car_type": "sedan"
    }
    result = calc.calculate(partial_dict)
    assert result.score == 80  # 100 - 15 - 5
    assert result.band == "High" # Still >= 70


def test_rank_calculator_respects_risk_tolerance():
    """Business rule: A risk-averse user ('low') will rank a safe car higher than a risky car,
    even if the risky car has a better match score."""
    calc = RankCalculator()
    # Car A: Good match (90), but risky (50), confidence 100
    # Car B: Poor match (70), but safe (0), confidence 100
    car_a = calc.rank(90.0, 50.0, 100, "low").final_score
    car_b = calc.rank(70.0, 0.0, 100, "low").final_score
    
    # With risk tolerance "low", risk has a higher weight, so Car B should win.
    assert car_b > car_a


def test_insurance_advisor_business_rules():
    """New Feature: Verify the Strategy Pattern produces the exact same rules
    as the original procedural if/else statement."""
    advisor = InsuranceAdvisor()

    # 1. Missing Data (price is None)
    car_missing = CarListing({"coe_left_months": 60})
    assert advisor.recommend(car_missing).coverage is None

    # 2. High Value (>= 80k)
    car_high = CarListing({"price": 85000, "coe_left_months": 60})
    assert advisor.recommend(car_high).coverage == "comprehensive"

    # 3. Low Value + Short COE (<= 20k and <= 24 months)
    car_low = CarListing({"price": 15000, "coe_left_months": 12})
    assert advisor.recommend(car_low).coverage == "third_party_only"

    # 4. Standard (falls through to else)
    car_standard = CarListing({"price": 50000, "coe_left_months": 60})
    assert advisor.recommend(car_standard).coverage == "third_party_fire_theft"


# ===========================================================================
# Pipeline Routing & Malformed AI Output
# ===========================================================================

def test_evaluate_recommendations_handles_malformed_ai_output():
    """Failure case: The AI hallucinates an ID that doesn't exist in the listings.
    The evaluator should skip it gracefully without crashing."""
    ai_response = {
        "recommended": [
            {"id": "a1", "reason": "Good car"},
            {"id": "hallucinated-id-999", "reason": "Fake car"}
        ]
    }
    listings = [CarListing(SAMPLE_LISTING)]
    prefs = UserPreferences({})

    evaluator = ListingEvaluator()
    results = evaluator.evaluate_recommendations(ai_response, listings, prefs, TODAY)

    # Evaluation hides its parts behind __name-mangling, so read via to_dict()
    assert len(results) == 1
    result = results[0].to_dict()
    assert result["listing"]["id"] == "a1"
    assert result["ai_reason"] == "Good car"


def test_evaluate_recommendations_limits_top_results():
    """Routing: The pipeline should only return the top N results (MAX_RESULTS)."""
    listings = [
        CarListing({**SAMPLE_LISTING, "id": f"car_{i}"})
        for i in range(7)
    ]
    ai_response = {
        "recommended": [{"id": f"car_{i}", "reason": "Good"} for i in range(7)]
    }

    evaluator = ListingEvaluator()
    results = evaluator.evaluate_recommendations(ai_response, listings, UserPreferences({}), TODAY)

    assert len(results) == ListingEvaluator.MAX_RESULTS
    assert len(results) == 5
    # Read position via to_dict() — the attribute is private on purpose
    assert [r.to_dict()["rank"] for r in results] == [1, 2, 3, 4, 5]

# ===========================================================================
# Risk Tolerance Feature
# ===========================================================================

@pytest.mark.parametrize("answer, expected", [
    ("A", "low"), ("B", "moderate"), ("C", "high"),
    ("Low risk tolerance (prefer cars with no known issues)", "low"),
    ("Moderate risk tolerance (some minor issues are acceptable)", "moderate"),
    ("High risk tolerance (willing to consider cars with potential issues)", "high"),
    ("D", None),        # ← "No preference" key (worth covering now that I can see it)
    (None, None), ("", None),
])
def test_user_preferences_parses_risk_tolerance(answer, expected):
    """UserPreferences correctly decodes both the MCQ key and the choice text."""
    answers = {} if answer is None else {"risk_tolerance": answer}
    assert UserPreferences(answers).risk_tolerance == expected


def test_rank_weights_actually_change_with_tolerance():
    """Prove the tolerance argument influences the score — same inputs, different outputs."""
    calc = RankCalculator()
    scores = {t: calc.rank(85.0, 22.5, 90, t).final_score
              for t in ("low", "moderate", "high")}

    # A well-matched car should score progressively higher as the user
    # tolerates more risk (match weight goes up).
    assert scores["high"] > scores["moderate"] > scores["low"], scores

    # And it must not silently fall back to the same value.
    assert len(set(scores.values())) == 3, scores


def test_risk_tolerance_flips_the_winner():
    """Same two cars, opposite winners depending on tolerance — proves the
    feature changes *routing*, not just numbers."""
    calc = RankCalculator()
    # Car A: strong match (90), high risk (50)
    # Car B: weaker match (70), low risk (10)
    a_low, b_low   = (calc.rank(90, 50, 100, "low").final_score,
                      calc.rank(70, 10, 100, "low").final_score)
    a_high, b_high = (calc.rank(90, 50, 100, "high").final_score,
                      calc.rank(70, 10, 100, "high").final_score)

    # Cautious user: safer car wins
    assert b_low > a_low,   f"low tolerance: expected safer car to win, got A={a_low} B={b_low}"
    # Risk-tolerant user: better-matched car wins
    assert a_high > b_high, f"high tolerance: expected better match to win, got A={a_high} B={b_high}"


def test_evaluator_propagates_tolerance_end_to_end():
    """The final rank_score must differ when the user's tolerance differs —
    proving prefs.risk_tolerance is threaded through ListingEvaluator."""
    evaluator = ListingEvaluator()
    listing = CarListing(SAMPLE_LISTING)

    low  = evaluator.evaluate(listing, UserPreferences({"risk_tolerance": "A"}), TODAY)
    high = evaluator.evaluate(listing, UserPreferences({"risk_tolerance": "C"}), TODAY)

    assert low.to_dict()["rank_score"] != high.to_dict()["rank_score"]