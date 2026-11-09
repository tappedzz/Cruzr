from dataclasses import dataclass
from logic_layer.serialisable import Serialisable

@dataclass
class ConfidenceResult(Serialisable):
    score: int
    band: str
    breakdown: list[dict]
    
    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "band": self.band,
            "breakdown": self.breakdown
        }