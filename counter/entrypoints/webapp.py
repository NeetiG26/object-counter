from io import BytesIO

from flask import Flask, request, jsonify
from PIL import Image
from werkzeug.exceptions import BadRequest, HTTPException

from counter import config

DEFAULT_THRESHOLD = 0.5


def create_app():
    """Create the Flask app. The use cases are built once, at startup."""
    app = Flask(__name__)
    # One detector (and one loaded model) shared by both endpoints.
    object_detector = config.get_object_detector()
    count_repo = config.get_count_repo()
    count_action = config.get_count_action(object_detector, count_repo)
    predictions_action = config.get_predictions_action(object_detector)
    existing_count_action = config.get_existing_count_action(count_repo)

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

    # Returns the predictions over the threshold. Does not change the stored totals.
    @app.route('/counts', methods=['GET'])
    def get_existing_counts():
        classes = request.args.get('classes')
        object_classes = classes.split(',') if classes else None
        return jsonify(existing_count_action.execute(object_classes))

    @app.route('/health', methods=['GET'])
    def get_health():
        if count_repo.health_check():
            return jsonify({'status': 'ok'})
        else:
            return jsonify(status='unavailable', database='down'), 503

    # Every HTTP error as JSON instead of an HTML page: our own 400s for invalid input,
    # and Flask's errors such as 404 (unknown URL) and 405 (wrong method).
    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    return app


def _read_image_and_threshold():
    """Read and validate the threshold and uploaded image from the form data.

    Validation happens here, before any use case runs, so invalid input never
    reaches the model or changes the stored totals.
    """
    return _read_image(), _read_threshold()


def _read_threshold() -> float:
    raw_threshold = request.form.get('threshold')
    if raw_threshold is None:
        return DEFAULT_THRESHOLD
    try:
        threshold = float(raw_threshold)
    except ValueError:
        raise BadRequest("'threshold' must be a number from 0 to 1") from None
    # Also rejects 'nan', because every comparison with nan is False.
    if not 0 <= threshold <= 1:
        raise BadRequest("'threshold' must be a number from 0 to 1")
    return threshold


def _read_image() -> BytesIO:
    uploaded_file = request.files.get('file')
    # A form field sent with no file selected arrives with an empty file name.
    if uploaded_file is None or uploaded_file.filename == '':
        raise BadRequest("'file' is required")
    image = BytesIO()
    uploaded_file.save(image)
    try:
        Image.open(image).verify()  # checks the file is a readable image, without decoding it fully
    except (OSError, SyntaxError):  # Pillow raises these for unknown or corrupt files
        raise BadRequest("'file' must be an image, for example JPEG or PNG") from None
    image.seek(0)  # rewind, so the detector reads the image from the start
    return image


if __name__ == '__main__':
    app = create_app()
    app.run('0.0.0.0', debug=True)
