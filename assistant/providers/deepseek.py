"""The client of DeepSeek: OpenAI's Chat Completions format at DeepSeek's address
(``https://api.deepseek.com``), and every model it lists is a chat model.

Its models are not told whether to reason: DeepSeek's own API names its switch otherwise than Alibaba's, which serves
them too, and it has not been tried; they answer as they would by default."""

from typing import Any

from assistant.providers.base import TurnRequest
from assistant.providers.openai import OpenAIProvider


class DeepSeekProvider(OpenAIProvider):
    kind = "deepseek"

    @staticmethod
    def is_newer(model_id: str) -> bool:
        return False

    def reasoning_fields(self, req: TurnRequest) -> dict[str, Any]:
        return {}

    def is_chat_model(self, model_id: str) -> bool:
        return True
