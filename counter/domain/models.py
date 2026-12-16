from dataclasses import dataclass
from typing import List


@dataclass
class Box:
    """Bounding box with coordinates normalised to 0-1 (fractions of image width and height)."""
    xmin: float
    ymin: float
    xmax: float
    ymax: float


@dataclass
class Prediction:
    """One detected object: its class, confidence score (0-1) and location."""
    class_name: str
    score: float
    box: Box


@dataclass
class ObjectCount:
    """Number of objects of one class."""
    object_class: str
    count: int


@dataclass
class CountResponse:
    """Counts found in the current image, plus the running totals across all images."""
    current_objects: List[ObjectCount]
    total_objects: List[ObjectCount]

@dataclass
class ExistingCountResponse:
    """Counts found in the current image, plus the running totals across all images."""
    total_objects: List[ObjectCount]
