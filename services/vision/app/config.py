from __future__ import annotations
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class VisionSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    vision_internal_api_key: str = ""
    vision_model_provider: str = "opencv_sface"
    vision_models_dir: str = "./models"
    vision_match_threshold: float = 0.55
    vision_passive_liveness_threshold: float = 0.65
    vision_min_blur_score: float = 35.0
    vision_min_brightness: float = 40.0
    vision_max_brightness: float = 225.0


@lru_cache
def get_vision_settings() -> VisionSettings:
    return VisionSettings()
