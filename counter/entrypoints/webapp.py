from io import BytesIO

from flask import Flask, request, jsonify

from counter import config

def create_app():
    """Create the Flask app. The use cases are built once, at startup."""
    app = Flask(__name__)
    # One detector (and one loaded model) shared by both endpoints.
    object_detector = config.get_object_detector()
    count_action = config.get_count_action(object_detector)
    predictions_action = config.get_predictions_action(object_detector)

    # Counts objects per class and adds them to the stored totals.
    @app.route('/object-count', methods=['POST'])
    def object_detection():
        image, threshold = _read_image_and_threshold()
        return jsonify(count_action.execute(image, threshold))

    # Returns the predictions over the threshold. Does not change the stored totals.
    @app.route('/predictions', methods=['POST'])
    def predictions():
        image, threshold = _read_image_and_threshold()
        return jsonify(predictions=predictions_action.execute(image, threshold))

    return app


def _read_image_and_threshold():
    """Read the uploaded image and threshold (default 0.5) from the form data."""
    threshold = float(request.form.get('threshold', 0.5))
    image = BytesIO()
    request.files['file'].save(image)
    return image, threshold


if __name__ == '__main__':
    app = create_app()
    app.run('0.0.0.0', debug=True)
