import logging
from config.settings import settings
from openai import OpenAI

logger = logging.getLogger(__name__)


class OpenAILLM:
    def __init__(self):
        self._init_client()

    def _init_client(self):
        if not settings.OPENAI_API_KEY:
            raise ValueError(
                "API_KEY 未配置，请设置环境变量 DEEPSEEK_API_KEY 或 DOUBAO_API_KEY"
            )
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL
        )
        self.model = settings.OPENAI_MODEL

    def reload(self):
        settings.reload()
        self._init_client()

    def chat(self, messages: list) -> str:
        """调用大模型并返回回复内容，失败时抛出异常"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"大模型调用失败：{e}", exc_info=True)
            raise RuntimeError(f"大模型调用失败：{str(e)}") from e
