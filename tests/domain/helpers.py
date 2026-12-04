from counter.domain.models import Prediction, Box


def generate_prediction(class_name, score=1.0):
    """Build a Prediction for tests; the box is irrelevant here."""
    return Prediction(class_name=class_name, score=score, box=Box(0, 0, 0, 0))
