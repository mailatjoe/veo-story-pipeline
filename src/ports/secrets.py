from typing import Protocol

from config.settings import settings


class Secrets(Protocol):
    def get(self, name: str) -> str: ...


class EnvSecrets:
    def get(self, name: str) -> str:
        return getattr(settings, name.lower())
