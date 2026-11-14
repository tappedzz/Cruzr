from logic_layer.serialisable import Serialisable
from logic_layer.match.match_result import MatchResult
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.confidence_result import ConfidenceResult
from logic_layer.rank_result import RankResult
from logic_layer.insurance.insurance_recommendation import InsuranceRecommendation
from shared.car_listing import CarListing


class Evaluation(Serialisable):
    """Holds the complete evaluation result for a single listing."""

    def __init__(
        self,
        listing: CarListing,
        match: MatchResult,
        risk: RiskAssessment,
        confidence: ConfidenceResult,
        rank_result: RankResult,
        insurance: InsuranceRecommendation,
        warnings: list[str],
        ai_reason: str = None
    ):
        self.__listing = listing
        self.__match = match
        self.__risk = risk
        self.__confidence = confidence
        self.__rank_result = rank_result
        self.__insurance = insurance
        self.__warnings = list(warnings)
        self.__ai_reason = ai_reason
        self.__position = None   # set once all listings are ranked

    @property
    def route(self) -> str:
        return self.__match.band

    @property
    def risk_label(self) -> str:
        return f"{self.__risk.category} risk, {self.__confidence.band.lower()} confidence"

    @property
    def rank_score(self) -> float:
        return self.__rank_result.final_score

    def set_position(self, position: int):
        self.__position = position

    def to_dict(self) -> dict:
        """Flat dict in the shape io_layer displays and data_layer saves."""
        listing = self.__listing.to_dict()
        return {
            "platform": listing.get("platform"),
            "id": listing.get("id"),
            "title": listing.get("title"),
            "url": listing.get("url"),
            "price": listing.get("price"),

            **self.__match.to_dict(),   # match_score, match_band, match_flags, match_breakdown
            **self.__risk.to_dict(),    # risk_score, risk_category, risk_reasons, risk_breakdown

            "confidence": self.__confidence.score,
            "confidence_band": self.__confidence.band,
            "confidence_breakdown": self.__confidence.breakdown,

            "risk_label": self.risk_label,
            "warnings": self.__warnings,
            "rank_score": self.rank_score,
            "rank_breakdown": self.__rank_result.to_dict(),
            "route": self.route,
            "insurance": self.__insurance.to_dict(),
            "listing": listing,
            "ai_reason": self.__ai_reason,
            "rank": self.__position,   # 1 = best; IO shows this as "#1"
        }