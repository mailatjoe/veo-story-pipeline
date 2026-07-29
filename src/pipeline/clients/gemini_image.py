from google import genai
from google.genai import types


class GeminiImageClient:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def generate_image(self, prompt: str, *, reference_images: list[bytes] | None = None) -> bytes:
        parts = [
            types.Part.from_bytes(data=ref, mime_type="image/png")
            for ref in (reference_images or [])
        ]
        parts.append(types.Part.from_text(text=prompt))

        response = self._client.models.generate_content(
            model=self._model,
            contents=parts,
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
        candidates = response.candidates or []
        for candidate in candidates:
            if candidate.content is None:
                continue
            for part in candidate.content.parts or []:
                if part.inline_data and part.inline_data.data:
                    return part.inline_data.data
        raise RuntimeError("Gemini image response contained no image data")
