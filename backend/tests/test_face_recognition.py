import io
import base64
import numpy as np
from PIL import Image
import pytest
from app.services.face_recognition import FaceRecognitionService


@pytest.fixture
def face_service():
    return FaceRecognitionService(threshold=0.40)


def create_dummy_base64_image(color=(200, 200, 200), size=(100, 100)) -> str:
    """Creates a valid JPEG base64 Data URL for testing."""
    img = Image.new("RGB", size, color=color)
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64_str}"


def test_decode_base64_image(face_service):
    data_url = create_dummy_base64_image()
    bgr_img = face_service.decode_base64_image(data_url)
    assert isinstance(bgr_img, np.ndarray)
    assert bgr_img.shape[0] == 100
    assert bgr_img.shape[1] == 100
    assert bgr_img.shape[2] == 3


def test_decode_invalid_base64(face_service):
    with pytest.raises(ValueError, match="Empty or invalid image data"):
        face_service.decode_base64_image("")

    with pytest.raises(ValueError):
        face_service.decode_base64_image("invalid_base64_payload")


def test_calculate_cosine_distance(face_service):
    vec_a = [1.0, 0.0, 0.0]
    vec_b = [1.0, 0.0, 0.0]
    # Identical vectors should have distance 0.0
    dist_same = face_service.calculate_cosine_distance(vec_a, vec_b)
    assert pytest.approx(dist_same, abs=1e-5) == 0.0

    # Orthogonal vectors should have distance 1.0
    vec_c = [0.0, 1.0, 0.0]
    dist_ortho = face_service.calculate_cosine_distance(vec_a, vec_c)
    assert pytest.approx(dist_ortho, abs=1e-5) == 1.0


def test_aggregate_embeddings(face_service):
    # Two samples with slight variation
    emb1 = [1.0, 0.0, 0.0]
    emb2 = [0.0, 1.0, 0.0]
    agg = face_service.aggregate_embeddings([emb1, emb2])
    assert len(agg) == 3
    # L2 norm of normalized vector should be 1.0
    norm = np.linalg.norm(np.array(agg))
    assert pytest.approx(norm, abs=1e-5) == 1.0


def test_match_face(face_service):
    target = [1.0, 0.0, 0.0]
    candidates = [
        {"user_id": 1, "user_name": "Target User", "embedding": [0.99, 0.01, 0.0]},
        {"user_id": 2, "user_name": "Other User", "embedding": [0.0, 1.0, 0.0]},
    ]

    # Matches target within threshold 0.40
    matched, dist = face_service.match_face(target, candidates, custom_threshold=0.40)
    assert matched is not None
    assert matched["user_id"] == 1
    assert dist < 0.10

    # Unknown face when distance exceeds threshold
    unknown = [0.0, 0.0, 1.0]
    no_match, unknown_dist = face_service.match_face(unknown, candidates, custom_threshold=0.40)
    assert no_match is None
    assert unknown_dist > 0.40
