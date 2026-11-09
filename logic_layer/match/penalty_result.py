from logic_layer.serialisable import Serialisable


class PenaltyResult(Serialisable):
    """Outcome of one preference check: one line of the match breakdown."""

    UNKNOWN_PENALTY = 3   # added to the match penalty for each field the listing doesn't state

    def __init__(self, factor: str, penalty: float, flag: str, unknown_field: str, wanted: bool):
        self.__factor = factor
        self.__penalty = penalty
        self.__flag = flag
        self.__unknown_field = unknown_field
        self.__wanted = wanted

    @property
    def factor(self) -> str:
        return self.__factor

    @property
    def penalty(self) -> float:
        return self.__penalty

    @property
    def flag(self) -> str:
        return self.__flag

    @property
    def is_unknown(self) -> bool:
        return self.__unknown_field is not None

    @staticmethod
    def no_preference(factor: str) -> "PenaltyResult":
        """The user has no preference for this factor."""
        return PenaltyResult(factor, 0, None, None, False)

    @staticmethod
    def unknown(factor: str, field: str) -> "PenaltyResult":
        """The user has a preference but the listing doesn't state the field."""
        return PenaltyResult(factor, 0, None, field, True)

    def to_dict(self) -> dict:
        return {
            "factor": self.__factor,
            "penalty": self.__penalty,
            "flag": self.__flag,
            "unknown": self.__unknown_field,
            "wanted": self.__wanted,
            "unknown_penalty": PenaltyResult.UNKNOWN_PENALTY if self.is_unknown else 0,
        }
    