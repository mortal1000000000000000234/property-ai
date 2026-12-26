from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """启动时读取并校验配置，系统环境变量优先于项目 .env。"""

    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    deepseek_api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    deepseek_model: str = Field(default="deepseek-flash", pattern=r"^[a-zA-Z0-9._-]{1,80}$")
    model_timeout_seconds: float = Field(default=20, gt=0, le=120)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    boss_project_ids: list[int] | None = None
    log_to_file: bool = True
    platform_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8001")
    platform_timeout_seconds: float = Field(default=5, gt=0, le=60)

    @property
    def configured(self) -> bool:
        return bool(self.deepseek_api_key.get_secret_value().strip())

