import httpx
from app.config import Settings


class BaseLLMProvider:
    name = "none"

    def generate(self, prompt: str) -> str | None:
        return None


class OllamaProvider(BaseLLMProvider):
    name = "ollama"

    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    def generate(self, prompt: str) -> str | None:
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False},
                timeout=20.0,
            )
            response.raise_for_status()
            return response.json().get("message", {}).get("content")
        except (httpx.HTTPError, ValueError):
            return None


class CloudProvider(BaseLLMProvider):
    name = "cloud"

    def __init__(self, settings: Settings):
        self.api_key = settings.cloud_api_key
        self.base_url = settings.cloud_base_url.rstrip("/")
        self.model = settings.cloud_model

    def generate(self, prompt: str) -> str | None:
        if not self.api_key:
            return None
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.1},
                timeout=20.0,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            return content
        except (httpx.HTTPError, KeyError, IndexError, ValueError):
            return None


def create_provider(settings: Settings) -> BaseLLMProvider:
    provider = settings.llm_provider.lower()
    if provider == "ollama":
        return OllamaProvider(settings)
    if provider == "cloud":
        return CloudProvider(settings)
    return BaseLLMProvider()
