"""Cloud and local vision backends that share one call shape."""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Protocol

import httpx


class VisionProvider(Protocol):
    def complete(self, prompt: str, image_paths: list[Path]) -> str:
        """Return the model's raw text for a prompt plus screenshots."""


def _data_url(path: Path) -> str:
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{payload}"


class OpenAIVisionProvider:
    """GPT-4o, or any OpenAI-compatible vision chat endpoint."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 90,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete(self, prompt: str, image_paths: list[Path]) -> str:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        content: list[dict] = [{"type": "text", "text": prompt}]
        for path in image_paths:
            content.append(
                {"type": "image_url", "image_url": {"url": _data_url(path)}}
            )
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": 0,
                "messages": [{"role": "user", "content": content}],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


class OllamaVisionProvider:
    """Local LLaVA (or another vision model) served by Ollama."""

    def __init__(
        self,
        model: str = "llava",
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 180,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete(self, prompt: str, image_paths: list[Path]) -> str:
        images = [
            base64.b64encode(path.read_bytes()).decode("ascii")
            for path in image_paths
        ]
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "messages": [
                    {"role": "user", "content": prompt, "images": images}
                ],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["message"]["content"]


class ScriptedVisionProvider:
    """Returns canned responses. Used by tests and never by the API default."""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)

    def complete(self, prompt: str, image_paths: list[Path]) -> str:
        if not self.responses:
            raise RuntimeError("Scripted vision provider ran out of responses")
        return self.responses.pop(0)


def get_provider() -> VisionProvider:
    name = os.getenv("VLM_PROVIDER", "openai").strip().lower()
    if name == "ollama":
        return OllamaVisionProvider(
            model=os.getenv("OLLAMA_MODEL", "llava"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        )
    if name == "openai":
        return OpenAIVisionProvider(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        )
    raise ValueError("VLM_PROVIDER must be openai or ollama")
