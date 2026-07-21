import json
import os
from typing import Optional, Dict, Any

import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()


class GeminiClient:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")
        genai.configure(api_key=self.api_key)
        self.model = self._load_best_available_model()

    def _load_best_available_model(self):
        candidates = [
            "gemini-1.5-flash",
            "gemini-1.5-pro",
            "gemini-1.0-pro",
        ]
        for model_name in candidates:
            try:
                return genai.GenerativeModel(model_name)
            except Exception:
                continue
        return genai.GenerativeModel("gemini-1.5-flash")

    def _extract_json(self, raw_text: str) -> Dict[str, Any]:
        text = (raw_text or "").strip()
        if not text:
            return {}
        try:
            return json.loads(text)
        except Exception:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(text[start : end + 1])
                except Exception:
                    return {}
        return {}

    def generate_json(self, prompt: str, fallback: Dict[str, Any]) -> Dict[str, Any]:
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            parsed = self._extract_json(getattr(response, "text", ""))
            return parsed or fallback
        except Exception:
            return fallback

    def generate_text(self, prompt: str, fallback: str = "") -> str:
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(temperature=0.3),
            )
            return (getattr(response, "text", "") or "").strip() or fallback
        except Exception:
            return fallback


_gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client