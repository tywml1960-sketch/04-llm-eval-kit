"""Minimal OpenAI-compatible chat client with retries, built on urllib."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request


class ChatError(RuntimeError):
    """Raised when the endpoint fails after every retry."""


class ChatClient:
    """Talks to any /chat/completions endpoint (SeoraAI, OpenAI, Ollama, vLLM)."""

    RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        model: str = "",
        timeout: float = 60.0,
        max_retries: int = 3,
        backoff: float = 0.5,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def complete(self, prompt: str, system: str | None = None, temperature: float = 0.0) -> str:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = {"model": self.model, "messages": messages, "temperature": temperature}
        data = self._post(payload)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ChatError(f"رد غير متوقع من السيرفر: {data!r}") from exc

    def _post(self, payload: dict) -> dict:
        body = json.dumps(payload).encode("utf-8")
        url = f"{self.base_url}/chat/completions"
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(url, data=body, headers=self._headers(), method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:300]
                last_error = ChatError(f"HTTP {exc.code}: {detail}")
                if exc.code not in self.RETRY_STATUS or attempt == self.max_retries:
                    raise last_error from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = ChatError(f"مش قادر أوصل للسيرفر: {exc}")
                if attempt == self.max_retries:
                    raise last_error from exc
            time.sleep(self.backoff * (2**attempt))
        raise last_error or ChatError("فشل غير معروف")
