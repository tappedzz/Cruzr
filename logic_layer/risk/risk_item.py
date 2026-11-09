from logic_layer.serialisable import Serialisable


class RiskItem(Serialisable):
    """Outcome of one risk factor: one line of the risk breakdown."""

    def __init__(self, factor: str, points: float, reason: str, unknown: bool):
        self.__factor = factor
        self.__points = points
        self.__reason = reason
        self.__unknown = unknown

    @property
    def factor(self) -> str:
        return self.__factor

    @property
    def points(self) -> float:
        return self.__points

    @property
    def reason(self) -> str:
        return self.__reason

    @property
    def is_unknown(self) -> bool:
        return self.__unknown

    def to_dict(self) -> dict:
        return {
            "factor": self.__factor,
            "points": self.__points,
            "reason": self.__reason,
            "unknown": self.__unknown,
        }