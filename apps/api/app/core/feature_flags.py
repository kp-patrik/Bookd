from app.core.config import get_settings


def ai_features_enabled() -> bool:
    return get_settings().ai_enabled
