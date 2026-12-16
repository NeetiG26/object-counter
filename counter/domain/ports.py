from abc import ABC, abstractmethod
from typing import BinaryIO, List, Dict

from counter.domain.models import Prediction, ObjectCount


# Ports: the interfaces the domain depends on. Adapters implement them.

class ObjectDetector(ABC):
    """Finds objects in an image."""

    @abstractmethod
    def predict(self, image: BinaryIO) -> List[Prediction]:
        """Return every detected object, without any score filtering."""
        raise NotImplementedError


class ObjectCountRepo(ABC):
    """Stores the running total of detected objects per class."""

    @abstractmethod
    def read_values(self, object_classes: List[str] = None) -> List[ObjectCount]:
        """Return the totals for the given classes, or for all classes if none are given."""
        raise NotImplementedError

    @abstractmethod
    def update_values(self, new_values: List[ObjectCount]):
        """Add the given counts to the stored totals."""
        raise NotImplementedError

    def health_check(self) -> bool:
        """Return True if the store is reachable. Stores with nothing to check stay healthy."""
        return True

