"""统一异步模型接口。供应商请求格式和异常转换只在这里处理。"""

import asyncio
from typing import Protocol

import httpx

from app.config import Settings


class Model(Protocol):
    async def complete(self, prompt: str, *, system: str = "", max_tokens: int = 512) -> str: ...

    async def complete_json(self, prompt: str, *, system: str) -> str: ...


class ModelError(Exception):
    def __init__(self, code: str, status: int = 502):
        super().__init__(code)
        self.code = code
        self.status = status


class DeepSeek:
    URL = "https://api.deepseek.com/chat/completions"

    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    async def complete(self, prompt: str, *, system: str = "", max_tokens: int = 512) -> str:
        return await self._request(prompt, system, max_tokens, json_mode=False)

    async def complete_json(self, prompt: str, *, system: str) -> str:
        return await self._request(prompt, system, 256, json_mode=True)

    async def _request(self, prompt: str, system: str, max_tokens: int, *, json_mode: bool) -> str:
        if not self.settings.configured:
            raise ModelError("model_not_configured", 503)
        if not prompt.strip() or max_tokens < 1:
            raise ValueError("请输入非空提示词，max_tokens 必须大于零")
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": prompt})
        key = self.settings.deepseek_api_key.get_secret_value().strip()
        try:
            async with asyncio.timeout(self.settings.model_timeout_seconds):
                response = await self.client.post(
                    self.URL,
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": self.settings.deepseek_model,
                        "messages": messages,
                        "thinking": {"type": "disabled"},
                        "max_tokens": max_tokens,
                        "stream": False,
                        **({"response_format": {"type": "json_object"}} if json_mode else {}),
                    },
                )
        except (TimeoutError, httpx.TimeoutException):
            raise ModelError("model_timeout", 504) from None
        except httpx.RequestError:
            raise ModelError("model_unreachable", 502) from None
        if response.status_code in (401, 403):
            raise ModelError("model_auth_failed")
        if response.status_code == 402:
            raise ModelError("model_insufficient_balance", 503)
        if response.status_code == 429:
            raise ModelError("model_rate_limited", 503)
        if not response.is_success:
            raise ModelError("model_upstream_error")
        try:
            text = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            raise ModelError("model_invalid_response") from None
        if not isinstance(text, str) or not text.strip():
            raise ModelError("model_empty_response")
        return text.strip()
