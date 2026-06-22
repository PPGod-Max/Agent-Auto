import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# ======================
# 自动加载 .env 文件
# ======================
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    for line in _env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


class Settings:
    MAX_MEMORY_LENGTH = 10

    def __init__(self):
        self._load_env()
        self._update_config()

    def _load_env(self):
        _env_path = Path(__file__).resolve().parent.parent / ".env"
        if _env_path.exists():
            for line in _env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key:
                        os.environ[key] = value

    def _update_config(self):
        self.OPENAI_API_KEY = os.getenv("DEEPSEEK_API_KEY", os.getenv("DOUBAO_API_KEY", ""))
        self.OPENAI_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", os.getenv("DOUBAO_BASE_URL", "https://api.deepseek.com/v1"))
        self.OPENAI_MODEL = os.getenv("DEEPSEEK_MODEL", os.getenv("DOUBAO_MODEL", "deepseek-chat"))

    def reload(self):
        self._load_env()
        self._update_config()
        if not self.OPENAI_API_KEY:
            logger.warning(
                "API_KEY 未设置，请通过环境变量配置。"
                "DeepSeek: DEEPSEEK_API_KEY\n"
                "豆包: DOUBAO_API_KEY"
            )


settings = Settings()
