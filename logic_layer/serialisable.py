from abc import ABC, abstractmethod


class Serialisable(ABC):
    """Interface: anything that can turn itself into a plain dict,
    so io can display it and data can save it as JSON."""

    @abstractmethod
    def to_dict(self) -> dict:
        pass