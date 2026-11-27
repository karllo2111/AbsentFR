import os
from typing import List, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "FaceAttend"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "super_secret_faceattend_key_for_dev_mode_change_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480  # 8 hours

    # Database
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3307
    DB_USER: str = "faceattend"
    DB_PASSWORD: str = "faceattend_secret"
    DB_NAME: str = "faceattend"

    # Timezone
    TIMEZONE: str = "Asia/Jakarta"

    # Face Recognition
    FACE_MODEL_NAME: str = "Facenet512"
    FACE_DETECTOR_BACKEND: str = "opencv"
    SIMILARITY_METRIC: str = "cosine"
    RECOGNITION_THRESHOLD: float = 0.40  # Cosine distance threshold: <= 0.40 is considered match
    ANTI_SPOOFING_BLUR_THRESHOLD: float = 25.0  # Min Laplacian variance (practical for laptop webcams)
    ENABLE_ANTI_SPOOFING: bool = True

    # Attendance Schedule & Late Policy
    DEFAULT_SESSION_CODE: str = "REGULAR"
    WORK_START_TIME: str = "08:00"  # Work start time in HH:MM (24-hour format)
    WORK_END_TIME: str = "17:00"  # Official work end time in HH:MM (24-hour format)
    LATE_TOLERANCE_MINUTES: int = 15  # Grace period minutes before marked as LATE

    # Admin seed credentials
    INITIAL_ADMIN_USERNAME: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = "admin123"

    # CORS
    CORS_ORIGINS: Union[str, List[str]] = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        if isinstance(self.CORS_ORIGINS, str):
            return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        return self.CORS_ORIGINS

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@"
            f"{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
