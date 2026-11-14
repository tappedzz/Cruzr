from dataclasses import dataclass
from logic_layer.serialisable import Serialisable

@dataclass
class InsuranceRecommendation(Serialisable):
    coverage: str | None
    reasons: list[str]
    alternatives: list[str]
    premium_estimate_sgd: float | None
    premium_status: str

    def to_dict(self) -> dict:
        # Keys match what io_layer's output display reads
        return {
            "recommended_coverage": self.coverage,
            "reason": self.reasons,
            "alternatives": self.alternatives,
            "premium_estimate_sgd": self.premium_estimate_sgd,
            "premium_status": self.premium_status
        }