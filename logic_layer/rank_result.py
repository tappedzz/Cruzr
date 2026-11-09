from dataclasses import dataclass
from logic_layer.serialisable import Serialisable

@dataclass
class RankResult(Serialisable):
    match_contribution: float
    risk_contribution: float
    confidence_multiplier: float
    base_score: float
    final_score: float
    
    def to_dict(self) -> dict:
        return {
            "match_contribution": self.match_contribution,
            "risk_contribution": self.risk_contribution,
            "confidence_multiplier": self.confidence_multiplier,
            "base_score": self.base_score,
            "final_score": self.final_score
        }