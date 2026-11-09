from abc import ABC, abstractmethod
from logic_layer.Insurance.insurance_recommendation import InsuranceRecommendation

class InsuranceRule(ABC):
    """Abstract base class for insurance recommendation rules."""

    @abstractmethod
    def applies(self, listing) -> bool:
        """Return True if this rule applies to the listing."""
        pass

    @abstractmethod
    def recommend(self, listing) -> InsuranceRecommendation:
        """Return the recommendation if this rule applies."""
        pass