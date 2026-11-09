from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.serialisable import Serialisable


class MatchResult(Serialisable):
    """The overall preference match for one listing, built from its penalty lines."""

    STRONG_MATCH_MIN = 91    # 91-100 Strong match (everything fits or one small miss)
    PARTIAL_MATCH_MIN = 65   # 65-90 Partial match, below 65 Weak match
    UNVERIFIED_LIMIT = 2     # this many unknown fields caps a Strong match at Partial

    def __init__(self, penalties: list[PenaltyResult], unknown_penalty: float):
        self.__penalties = list(penalties)
        self.__unknown_penalty = unknown_penalty

    @property
    def score(self) -> float:
        total = sum(p.penalty for p in self.__penalties) + self.__unknown_penalty
        return round(max(100.0 - total, 0.0), 1)

    @property
    def band(self) -> str:
        if self.score >= self.STRONG_MATCH_MIN:
            if len(self.unknown_fields) >= self.UNVERIFIED_LIMIT:
                return "Partial match"
            return "Strong match"
        if self.score >= self.PARTIAL_MATCH_MIN:
            return "Partial match"
        return "Weak match"

    @property
    def flags(self) -> list[str]:
        return [p.flag for p in self.__penalties if p.flag]

    @property
    def unknown_fields(self) -> list[str]:
        # PenaltyResult only exposes is_unknown, so the field name is read from its to_dict()
        return [p.to_dict()["unknown"] for p in self.__penalties if p.is_unknown]

    def to_dict(self) -> dict:
        return {
            "match_score": self.score,
            "match_band": self.band,
            "match_flags": self.flags,
            "match_breakdown": [p.to_dict() for p in self.__penalties],
        }
    