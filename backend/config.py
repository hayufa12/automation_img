import os
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_CLAUDE_CONFIG = str(Path.home() / ".claude-automation")


class Settings(BaseSettings):
    cdp_port: int = 9222
    output_dir: str = "./output"
    claude_automation_config_dir: str = _DEFAULT_CLAUDE_CONFIG

    model_config = SettingsConfigDict(env_file=".env")


@lru_cache
def get_settings() -> Settings:
    return Settings()
