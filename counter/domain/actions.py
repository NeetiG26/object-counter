from typing import List

from PIL import Image

from counter.debug import draw
from counter.domain.models import CountResponse, Prediction, ExistingCountResponse
from counter.domain.ports import ObjectDetector, ObjectCountRepo
from counter.domain.predictions import over_threshold, count


# Use cases: what the application does, independent of HTTP, models and databases.

class ListValidPredictions:
    """Detects objects in an image and returns those over the threshold. Read-only."""

    def __init__(self, object_detector: ObjectDetector):
        self.__object_detector = object_detector

    def execute(self, image, threshold) -> List[Prediction]:
        predictions = self.__object_detector.predict(image)
        self.__debug_image(image, predictions, "all_predictions.jpg")
        valid_predictions = list(over_threshold(predictions, threshold=threshold))
        self.__debug_image(image, valid_predictions,
                           f"valid_predictions_with_threshold_{threshold}.jpg")
        return valid_predictions

    @staticmethod
    def __debug_image(image, predictions, image_name):
        # Saves the image with boxes drawn to tmp/debug. Runs unless Python is started with -O.
        if __debug__ and image is not None:
            image = Image.open(image)
            draw(predictions, image, image_name)


class CountDetectedObjects:
    """Counts the valid predictions per class and adds them to the stored totals."""

    def __init__(self, object_detector: ObjectDetector, object_count_repo: ObjectCountRepo):
        # Reuses ListValidPredictions so both endpoints detect and filter the same way.
        self.__list_predictions = ListValidPredictions(object_detector)
        self.__object_count_repo = object_count_repo

    def execute(self, image, threshold) -> CountResponse:
        predictions = self.__list_predictions.execute(image, threshold)
        object_counts = count(predictions)
        self.__object_count_repo.update_values(object_counts)
        total_objects = self.__object_count_repo.read_values()
        return CountResponse(current_objects=object_counts, total_objects=total_objects)


class GetCounts:
    def __init__(self, object_count_repo: ObjectCountRepo):
            # Reuses ListValidPredictions so both endpoints detect and filter the same way.
            self.__object_count_repo = object_count_repo

    def execute(self, object_classes=None) -> ExistingCountResponse:
            total_objects = self.__object_count_repo.read_values(object_classes)
            return ExistingCountResponse(total_objects=total_objects)