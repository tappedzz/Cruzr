from logic_layer.serialisable import Serialisable
from logic_layer.match.match_result import MatchResult
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.confidence_result import ConfidenceResult
from logic_layer.rank_result import RankResult
from logic_layer.insurance.insurance_recommendation import InsuranceRecommendation

class Evaluation(Serialisable):
    """Holds the complete evaluation result for a single listing."""
    
    def __init__(
        self,
        listing,
        match: MatchResult,
        risk: RiskAssessment,
        confidence: ConfidenceResult,
        rank: RankResult,
        insurance: InsuranceRecommendation,
        warnings: list[str],
        ai_reason: str = None
    ):
        self.listing = listing
        self.match = match
        self.risk = risk
        self.confidence = confidence
        self.rank = rank
        self.insurance = insurance
        self.warnings = warnings
        self.ai_reason = ai_reason
        self._position = None

    @property
    def position(self) -> int:
        return self._position

    def set_position(self, position: int):
        self._position = position

    @property
    def route(self) -> str:
        return self.match.band

    @property
    def risk_label(self) -> str:
        return f"{self.risk.category} risk, {self.confidence.band.lower()} confidence"

    @property
    def rank_score(self) -> float:
        return self.rank.final_score

    def to_dict(self) -> dict:
        return {
            "listing": self.listing.to_dict() if hasattr(self.listing, 'to_dict') else self.listing,
            "match": self.match.to_dict(),
            "risk": self.risk.to_dict(),
            "confidence": self.confidence.to_dict(),
            "rank": self.rank.to_dict(),
            "insurance": self.insurance.to_dict(),
            "warnings": self.warnings,
            "ai_reason": self.ai_reason,
            "position": self.position,
            "route": self.route,
            "risk_label": self.risk_label,
            "rank_score": self.rank_score,
        }