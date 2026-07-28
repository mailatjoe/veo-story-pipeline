from google import genai
from google.genai import types


class GeminiTextClient:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def generate(self, system: str, user: str) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=user,
            config=types.GenerateContentConfig(system_instruction=system),
        )
        return response.text or ""

    @staticmethod
    def list_models(api_key: str) -> list[str]:
        client = genai.Client(api_key=api_key)
        return sorted(m.name for m in client.models.list() if m.name)
