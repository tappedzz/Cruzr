from logic_layer.risk.risk_item import RiskItem
from logic_layer.serialisable import Serialisable


class RiskAssessment(Serialisable):
    """The overall risk for one listing, built from its risk lines."""

    MAX_RISK = 100
    LOW_RISK_MAX = 29      # 0-29 Low
    MEDIUM_RISK_MAX = 59   # 30-59 Medium, 60-100 High

    def __init__(self, items: list[RiskItem]):
        self.__items = list(items)

    @property
    def score(self) -> float:
        return min(sum(item.points for item in self.__items), self.MAX_RISK)

    @property
    def category(self) -> str:
        if self.score <= self.LOW_RISK_MAX:
            return "Low"
        if self.score <= self.MEDIUM_RISK_MAX:
            return "Medium"
        return "High"

    @property
    def reasons(self) -> list[str]:
        return [item.reason for item in self.__items if item.points > 0]

    def to_dict(self) -> dict:
        return {
            "risk_score": self.score,
            "risk_category": self.category,
            "risk_reasons": self.reasons,
            "risk_breakdown": [item.to_dict() for item in self.__items],
        }
    