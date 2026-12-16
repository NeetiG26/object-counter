import io
import json

import pytest

from pathlib import Path
from counter.entrypoints.webapp import create_app


# These tests run in dev mode: FakeObjectDetector (one cat, score 0.999) and CountInMemoryRepo.

@pytest.fixture
def client():
    app = create_app()
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

@pytest.fixture
def image_path():
    ref_dir = Path(__file__).parent
    return ref_dir.parent.parent / "resources" / "images" / "boy.jpg"


def test_object_detection(client, image_path):
    # Load the image from the path resource/boy.jpg
    with open(image_path, 'rb') as f:
        image_data = f.read()
    image = io.BytesIO(image_data)

    data = {
        'threshold': '0.9',
        'model_name': 'ssd_mobilenet_v2',
    }
    data['file'] = (image, 'test.jpg')

    # Make a test request to the object_detection endpoint
    response = client.post('/object-count', data = data,
        content_type='multipart/form-data', buffered=True)

    # Check that the count_action was called with the correct arguments and
    # and status code is correct(Integration test)
    assert response.status_code == 200
    assert json.loads(response.data) != None


def _post(client, path, image_path, threshold):
    """Send the image and threshold to an endpoint as multipart form data."""
    with open(image_path, 'rb') as f:
        data = {'threshold': str(threshold), 'file': (io.BytesIO(f.read()), 'test.jpg')}
    return client.post(path, data=data, content_type='multipart/form-data')


def test_predictions_returns_predictions_over_threshold(client, image_path):
    response = _post(client, '/predictions', image_path, 0.9)

    assert response.status_code == 200
    assert response.get_json() == {'predictions': [{
        'class_name': 'cat',
        'score': 0.999190748,
        'box': {'xmin': 0.367288858, 'ymin': 0.278333426,
                'xmax': 0.735821366, 'ymax': 0.6988855},
    }]}


def test_predictions_returns_empty_list_below_threshold(client, image_path):
    response = _post(client, '/predictions', image_path, 1.0)

    assert response.get_json() == {'predictions': []}


def test_predictions_does_not_update_counts(client, image_path):
    # Only the /object-count call should be counted.
    _post(client, '/predictions', image_path, 0.5)
    response = _post(client, '/object-count', image_path, 0.5)

    assert response.get_json()['total_objects'] == [{'object_class': 'cat', 'count': 1}]


# Input validation: both endpoints share the same checks and return JSON errors.

ENDPOINTS = ['/object-count', '/predictions']


@pytest.mark.parametrize('path', ENDPOINTS)
@pytest.mark.parametrize('threshold', ['abc', '', '-0.1', '1.5', 'nan'])
def test_rejects_invalid_threshold(client, image_path, path, threshold):
    response = _post(client, path, image_path, threshold)

    assert response.status_code == 400
    assert response.get_json() == {'error': "'threshold' must be a number from 0 to 1"}


@pytest.mark.parametrize('path', ENDPOINTS)
def test_rejects_missing_file(client, path):
    response = client.post(path, data={'threshold': '0.5'}, content_type='multipart/form-data')

    assert response.status_code == 400
    assert response.get_json() == {'error': "'file' is required"}


@pytest.mark.parametrize('path', ENDPOINTS)
def test_rejects_file_that_is_not_an_image(client, path):
    data = {'threshold': '0.5', 'file': (io.BytesIO(b'not an image'), 'notes.txt')}
    response = client.post(path, data=data, content_type='multipart/form-data')

    assert response.status_code == 400
    assert response.get_json() == {'error': "'file' must be an image, for example JPEG or PNG"}


def test_uses_default_threshold_when_none_is_sent(client, image_path):
    with open(image_path, 'rb') as f:
        data = {'file': (io.BytesIO(f.read()), 'test.jpg')}
    response = client.post('/predictions', data=data, content_type='multipart/form-data')

    # The fake cat (score 0.999) passes the default threshold of 0.5.
    assert response.status_code == 200
    assert len(response.get_json()['predictions']) == 1


def test_invalid_request_does_not_update_counts(client, image_path):
    _post(client, '/object-count', image_path, 'abc')
    response = _post(client, '/object-count', image_path, 0.5)

    assert response.get_json()['total_objects'] == [{'object_class': 'cat', 'count': 1}]


def test_unknown_url_returns_json_404(client):
    response = client.get('/unknown')

    assert response.status_code == 404
    assert 'error' in response.get_json()


def test_wrong_method_returns_json_405(client):
    response = client.get('/predictions')

    assert response.status_code == 405
    assert 'error' in response.get_json()

def test_counts_returns_totals_after_counting(client, image_path):
    _post(client, '/object-count', image_path, 0.5)
    response = client.get('/counts')
    assert response.status_code == 200
    assert response.get_json() == {'total_objects': [{'object_class': 'cat', 'count': 1}]}

def test_counts_filters_by_class(client, image_path):
    _post(client, '/object-count', image_path, 0.5)
    assert client.get('/counts?classes=dog').get_json() == {'total_objects': []}

def test_health_returns_ok(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'ok'}