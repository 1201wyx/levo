import os
from typing import Any, Optional

import requests

from app.core.config import settings


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 60.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_env(cls) -> Optional["LLMClient"]:
        base_url = (settings.LLM_BASE_URL or os.getenv("LLM_BASE_URL", "")).strip()
        model = (settings.LLM_MODEL or os.getenv("LLM_MODEL", "")).strip()
        api_key = (settings.LLM_API_KEY or os.getenv("LLM_API_KEY", "")).strip()
        timeout = float((str(settings.LLM_TIMEOUT_SECONDS) if settings.LLM_TIMEOUT_SECONDS else os.getenv("LLM_TIMEOUT_SECONDS", "60")).strip() or "60")
        if not base_url or not model:
            return None
        return cls(base_url=base_url, api_key=api_key, model=model, timeout_seconds=timeout)

    def chat_completions(self, messages: list[dict[str, Any]], temperature: float = 0.2) -> str:
        content = self._chat_openai_compatible(messages=messages, temperature=temperature)
        if content is not None:
            return content
        content = self._chat_ollama(messages=messages, temperature=temperature)
        if content is not None:
            return content
        raise RuntimeError("LLM request failed: no supported endpoint responded successfully.")

    def _chat_openai_compatible(self, messages: list[dict[str, Any]], temperature: float) -> Optional[str]:
        url = f"{self.base_url}/v1/chat/completions"
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=self.timeout_seconds)
        except Exception:
            return None
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            return None
        try:
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception:
            return None

    def _chat_ollama(self, messages: list[dict[str, Any]], temperature: float) -> Optional[str]:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        try:
            resp = requests.post(url, json=payload, timeout=self.timeout_seconds)
        except Exception:
            return None
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            return None
        try:
            data = resp.json()
            return data["message"]["content"]
        except Exception:
            return None
