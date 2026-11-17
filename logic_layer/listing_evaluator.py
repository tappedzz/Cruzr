from datetime import date

from logic_layer.confidence_calculator import ConfidenceCalculator
from logic_layer.evaluation import Evaluation
from logic_layer.insurance.insurance_advisor import InsuranceAdvisor
from logic_layer.match.preference_matcher import PreferenceMatcher
from logic_layer.rank_calculator import RankCalculator
from logic_layer.risk.risk_assessor import RiskAssessor
from logic_layer.warning_builder import WarningBuilder
from shared.car_listing import CarListing
from shared.user_preferences import UserPreferences


class ListingEvaluator:
    """Runs every business rule on the AI's recommended listings and ranks them.

    It creates and owns all of its parts (composition): they are built in
    __init__ and live exactly as long as the evaluator does.
    """

    MAX_RESULTS = 5   # the AI suggests up to 10 candidates; only the best 5 are shown

    def __init__(self):
        self.__matcher = PreferenceMatcher()
        self.__risk_assessor = RiskAssessor()
        self.__confidence = ConfidenceCalculator()
        self.__ranker = RankCalculator()
        self.__insurance = InsuranceAdvisor()
        self.__warnings = WarningBuilder()

    def evaluate(self, listing: CarListing, prefs: UserPreferences,
                 today: date = None, ai_reason: str = None) -> Evaluation:
        """Score one AI-enriched listing against the user's preferences."""
        match = self.__matcher.match(listing, prefs)
        risk = self.__risk_assessor.assess(listing, today)
        confidence = self.__confidence.calculate(listing.to_dict())
        rank_result = self.__ranker.rank(match.score, risk.score, confidence.score,
                                         prefs.risk_tolerance)
        insurance = self.__insurance.recommend(listing)
        warnings = self.__warnings.build(match, risk, confidence)
        return Evaluation(listing, match, risk, confidence, rank_result,
                          insurance, warnings, ai_reason)

    def evaluate_recommendations(self, ai_response: dict, listings: list,
                                 prefs: UserPreferences, today: date = None) -> list[Evaluation]:
        """Evaluate every listing the AI recommended, best first, top MAX_RESULTS only.

        Accepts either raw listing dicts (from the Data Layer) or CarListing objects
        (from callers that already have domain objects), so the boundary conversion
        lives here — the Logic Layer owns the domain model, not the caller.
        """
        by_id = {self.__as_listing(entry).id: self.__as_listing(entry) for entry in listings}
        evaluations = []
        for item in ai_response.get("recommended", []):
            listing = by_id.get(item["id"])
            if listing is None:
                continue   # the AI named a listing we don't have; skip it
            enriched = listing.merge_assessment(item)
            evaluations.append(self.evaluate(enriched, prefs, today, item["reason"]))
        return self.__rank_all(evaluations)

    @staticmethod
    def __as_listing(entry) -> CarListing:
        """Coerce a raw dict to a CarListing; pass an existing CarListing through."""
        return entry if isinstance(entry, CarListing) else CarListing(entry)

    def __rank_all(self, evaluations: list[Evaluation]) -> list[Evaluation]:
        """Sort best first, keep the top MAX_RESULTS and number them 1, 2, 3..."""
        ranked = sorted(evaluations, key=lambda e: -e.rank_score)[:self.MAX_RESULTS]
        for position, evaluation in enumerate(ranked, 1):
            evaluation.set_position(position)
        return ranked