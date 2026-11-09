from abc import ABC, abstractmethod
from datetime import date

from logic_layer.risk.risk_item import RiskItem
from shared.car_listing import CarListing


class RiskFactor(ABC):
    """Abstract base for one risk rule.

    Points are only added when an issue is confirmed. If the listing doesn't
    say, a smaller "unknown" amount is added instead.
    """

    def __init__(self, name: str):
        self._name = name

    @abstractmethod
    def assess(self, listing: CarListing, today: date = None) -> RiskItem:
        """Return this factor's line of the risk breakdown."""

    def _item(self, points: float, reason: str, unknown: bool = False) -> RiskItem:
        if points > 0:
            reason = f"{reason} (+{points})"
        return RiskItem(self._name, points, reason, unknown)