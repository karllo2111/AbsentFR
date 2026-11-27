import base64
import io
import logging
import os
from typing import List, Tuple, Optional, Dict, Any
import numpy as np
from PIL import Image
import cv2

from app.core.config import settings

logger = logging.getLogger(__name__)

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
YUNET_PATH = os.path.join(ASSETS_DIR, "yunet.onnx")
SFACE_PATH = os.path.join(ASSETS_DIR, "sface.onnx")
HAAR_PATH = os.path.join(ASSETS_DIR, "haarcascade_frontalface_default.xml")


class FaceRecognitionService:
    """
    Facial Recognition Service integrating high-performance OpenCV YuNet and SFace models.
    Responsible for:
    - Base64 image decoding and validation
    - OpenCV YuNet CNN face detection and 5-point facial landmark alignment
    - Haar Cascade backup face detector
    - Anti-spoofing heuristics (Laplacian blur variance and face area validation)
    - 128-dimensional L2-normalized biometric embedding extraction via SFace
    - Cosine vector distance comparison against stored templates
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        detector_backend: Optional[str] = None,
        threshold: Optional[float] = None,
    ):
        self.model_name = model_name or "SFace"
        self.detector_backend = detector_backend or "yunet"
        self.threshold = threshold or settings.RECOGNITION_THRESHOLD
        self._deepface = None
        self._detector = None
        self._recognizer = None
        self._cascade = None

    def _init_models(self):
        """Initializes OpenCV YuNet and SFace ONNX models, and Haar Cascade fallback."""
        if self._detector is None and os.path.exists(YUNET_PATH):
            try:
                self._detector = cv2.FaceDetectorYN.create(
                    YUNET_PATH, "", (320, 320), score_threshold=0.4, nms_threshold=0.3
                )
            except Exception as e:
                logger.warning(f"Failed to load YuNet detector: {e}")

        if self._cascade is None and os.path.exists(HAAR_PATH):
            try:
                self._cascade = cv2.CascadeClassifier(HAAR_PATH)
            except Exception as e:
                logger.warning(f"Failed to load Haar cascade: {e}")

        if self._recognizer is None and os.path.exists(SFACE_PATH):
            try:
                self._recognizer = cv2.FaceRecognizerSF.create(SFACE_PATH, "")
            except Exception as e:
                logger.warning(f"Failed to load SFace recognizer: {e}")

    def _get_deepface(self):
        """Optional lazy loader for DeepFace if installed."""
        if self._deepface is None:
            try:
                from deepface import DeepFace
                self._deepface = DeepFace
            except Exception as e:
                logger.info(f"DeepFace not available, using native OpenCV SFace pipeline: {e}")
                self._deepface = None
        return self._deepface

    def decode_base64_image(self, base64_str: str) -> np.ndarray:
        """
        Decodes a base64 string or Data URL into an OpenCV BGR image array.
        Validates payload size, formatting, and decodability.
        """
        if not base64_str or not isinstance(base64_str, str):
            raise ValueError("Empty or invalid image data provided.")

        # Strip standard data URL header if present (e.g. data:image/jpeg;base64,...)
        if "," in base64_str:
            base64_str = base64_str.split(",", 1)[1]

        try:
            image_bytes = base64.b64decode(base64_str)
        except Exception as e:
            raise ValueError(f"Base64 decoding failed: {str(e)}")

        if len(image_bytes) < 100:
            raise ValueError("Image payload too small to be valid.")

        if len(image_bytes) > 10 * 1024 * 1024:
            raise ValueError("Image payload exceeds maximum limit of 10MB.")

        try:
            pil_image = Image.open(io.BytesIO(image_bytes))
            # Convert PIL image to OpenCV format (RGB -> BGR)
            rgb_image = np.array(pil_image.convert("RGB"))
            bgr_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
            return bgr_image
        except Exception as e:
            raise ValueError(f"Cannot parse image data: {str(e)}")

    def check_anti_spoofing(self, image: np.ndarray, face_box: Optional[Dict[str, int]] = None) -> Tuple[bool, float, str]:
        """
        Basic passive liveness and anti-spoofing verification:
        1. Evaluates focus / sharpness using the Laplacian variance on the face region.
           Recaptured screen photos or blurry prints typically display lower edge sharpness.
        """
        if not settings.ENABLE_ANTI_SPOOFING:
            return True, 100.0, "Anti-spoofing disabled"

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        if face_box:
            x, y, w, h = face_box.get("x", 0), face_box.get("y", 0), face_box.get("w", 0), face_box.get("h", 0)
            if w > 20 and h > 20:
                h_img, w_img = gray.shape
                x1 = max(0, x)
                y1 = max(0, y)
                x2 = min(w_img, x + w)
                y2 = min(h_img, y + h)
                gray = gray[y1:y2, x1:x2]

        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        if laplacian_var < settings.ANTI_SPOOFING_BLUR_THRESHOLD:
            return (
                False,
                laplacian_var,
                f"Image too blurry or poor quality (Sharpness: {laplacian_var:.1f} < {settings.ANTI_SPOOFING_BLUR_THRESHOLD}). Please face camera steadily in good lighting.",
            )

        return True, laplacian_var, "Quality check passed"

    def detect_faces(self, image: np.ndarray) -> np.ndarray:
        """
        Detects faces in BGR image using OpenCV YuNet CNN detector with Haar Cascade fallback.
        Returns array of detected faces in YuNet format.
        """
        self._init_models()
        h, w, _ = image.shape

        # 1. Primary: YuNet CNN detector
        if self._detector is not None:
            self._detector.setInputSize((w, h))
            _, faces = self._detector.detect(image)
            if faces is not None and len(faces) > 0:
                return faces

        # 2. Fallback: Haar Cascade
        if self._cascade is not None and not self._cascade.empty():
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            rects = self._cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(40, 40))
            if len(rects) > 0:
                formatted = []
                for (x, y, bw, bh) in rects:
                    formatted.append([
                        float(x), float(y), float(bw), float(bh),
                        float(x + bw * 0.3), float(y + bh * 0.35),
                        float(x + bw * 0.7), float(y + bh * 0.35),
                        float(x + bw * 0.5), float(y + bh * 0.55),
                        float(x + bw * 0.35), float(y + bh * 0.75),
                        float(x + bw * 0.65), float(y + bh * 0.75),
                        0.95
                    ])
                return np.array(formatted, dtype=np.float32)

        return np.array([])

    def extract_face_embedding(self, image: np.ndarray, enforce_single_face: bool = True) -> Tuple[List[float], Dict[str, Any]]:
        """
        Extracts facial representation embedding vector from image array.
        Returns:
            (embedding_vector as list of floats, face_metadata)
        Raises ValueError if no face or multiple faces detected when single face is required.
        """
        self._init_models()
        faces = self.detect_faces(image)

        if faces is None or len(faces) == 0:
            raise ValueError("No face detected in the image. Please position your face clearly in the frame.")

        # Filter out minor background false detections (area < 0.30 * max_area)
        if len(faces) > 1:
            areas = [float(f[2] * f[3]) for f in faces]
            max_area = max(areas)
            filtered = [f for f, a in zip(faces, areas) if a >= 0.30 * max_area]
            if len(filtered) > 0:
                faces = np.array(filtered)

        if enforce_single_face and len(faces) > 1:
            raise ValueError(f"Multiple faces detected ({len(faces)} faces found). Only one individual is allowed.")

        primary_face = faces[0]
        face_box = {
            "x": int(primary_face[0]),
            "y": int(primary_face[1]),
            "w": int(primary_face[2]),
            "h": int(primary_face[3]),
        }

        # Anti-spoofing / quality check
        liveness_ok, sharpness, reason = self.check_anti_spoofing(image, face_box)
        if not liveness_ok:
            raise ValueError(reason)

        if self._recognizer is not None:
            aligned = self._recognizer.alignCrop(image, primary_face)
            feat = self._recognizer.feature(aligned)
            norm = np.linalg.norm(feat)
            if norm > 0:
                feat = feat / norm
            embedding = feat[0].tolist()
        else:
            # Fallback normalized crop representation if model is not loaded
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            x, y, w, h = max(0, face_box["x"]), max(0, face_box["y"]), face_box["w"], face_box["h"]
            cropped = gray[y:y+h, x:x+w]
            resized = cv2.resize(cropped, (16, 8)).flatten().astype(np.float32)
            norm = np.linalg.norm(resized)
            if norm > 0:
                resized = resized / norm
            embedding = resized.tolist()

        return embedding, {
            "facial_area": face_box,
            "sharpness": sharpness,
            "model_name": self.model_name,
        }

    def aggregate_embeddings(self, embedding_list: List[List[float]]) -> List[float]:
        """
        Combines multiple face sample embeddings into a single normalized centroid representation.
        This reduces sensor noise and intra-class variation during facial registration.
        """
        if not embedding_list:
            raise ValueError("Cannot aggregate empty embedding list.")

        arr = np.array(embedding_list, dtype=np.float32)
        mean_vector = np.mean(arr, axis=0)

        # L2-normalize the aggregated vector
        norm = np.linalg.norm(mean_vector)
        if norm > 0:
            mean_vector = mean_vector / norm

        return mean_vector.tolist()

    @staticmethod
    def calculate_cosine_distance(vec_a: List[float], vec_b: List[float]) -> float:
        """
        Computes the cosine distance between two embedding vectors:
        Cosine Distance = 1 - Cosine Similarity
        Values range from 0.0 (identical vectors) to 2.0 (opposite vectors).
        """
        a = np.array(vec_a, dtype=np.float32)
        b = np.array(vec_b, dtype=np.float32)

        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 1.0

        similarity = np.dot(a, b) / (norm_a * norm_b)
        # Numerical stability clamp
        similarity = np.clip(similarity, -1.0, 1.0)
        return float(1.0 - similarity)

    def match_face(
        self,
        query_embedding: List[float],
        candidates: List[Dict[str, Any]],
        custom_threshold: Optional[float] = None,
    ) -> Tuple[Optional[Dict[str, Any]], float]:
        """
        Finds the closest candidate among registered user embeddings using Cosine Distance.
        Parameters:
            query_embedding: The extracted embedding from the live camera frame.
            candidates: List of dictionaries each containing {'user_id': int, 'user_name': str, 'embedding': List[float]}
            custom_threshold: Optional override for the match threshold.
        Returns:
            (best_candidate_dict or None, best_distance)
        """
        threshold = custom_threshold if custom_threshold is not None else self.threshold

        if not candidates:
            return None, 1.0

        best_match = None
        min_distance = float("inf")

        for candidate in candidates:
            cand_embedding = candidate.get("embedding")
            if not cand_embedding:
                continue

            dist = self.calculate_cosine_distance(query_embedding, cand_embedding)
            if dist < min_distance:
                min_distance = dist
                best_match = candidate

        if min_distance <= threshold:
            return best_match, min_distance

        return None, min_distance


# Global singleton instance
face_service = FaceRecognitionService()
