"""Thin wrapper around the Gemini API.

The key is read from Streamlit secrets or the GEMINI_API_KEY environment
variable; it is never written to logs or reports. When no key is set, or every
model fails, the caller falls back to rule-based behaviour and the run log says
so.
"""
from __future__ import annotations

import json
import os
import re
import time

DEFAULT_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash"]

# Paid-tier list prices, USD per 1M text tokens (Google AI Studio pricing page,
# read 12 Dec 2026). Used only to show an estimated cost per run.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.6-flash": (0.75, 3.75),
}


class LLM:
    def __init__(self, api_key: str | None = None, models: list[str] | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.models = models or DEFAULT_MODELS
        self.client = None
        self.input_tokens = 0
        self.output_tokens = 0
        self.cost_usd = 0.0
        self.calls = 0
        self.last_model = None
        if self.api_key:
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
            except Exception:
                self.client = None

    @property
    def available(self) -> bool:
        return self.client is not None

    def generate(self, prompt: str, system: str, want_json: bool = False, temperature: float = 0.2) -> str | None:
        """Return the model's text, or None if no model could answer."""
        if not self.available:
            return None
        from google.genai import types
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json" if want_json else "text/plain",
        )
        for model in self.models:
            for attempt in range(2):
                try:
                    resp = self.client.models.generate_content(model=model, contents=prompt, config=cfg)
                    self._count(model, resp)
                    self.last_model = model
                    return (resp.text or "").strip()
                except Exception as e:
                    code = getattr(e, "code", None)
                    if code in (400, 401, 403):  # bad key or request: no point trying other models
                        return None
                    if code == 404:  # model name not available: try the next model
                        break
                    time.sleep(1.5 * (attempt + 1))
        return None

    def generate_json(self, prompt: str, system: str):
        text = self.generate(prompt, system, want_json=True)
        if text is None:
            return None
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    def _count(self, model, resp):
        self.calls += 1
        um = getattr(resp, "usage_metadata", None)
        if not um:
            return
        i = getattr(um, "prompt_token_count", 0) or 0
        o = (getattr(um, "candidates_token_count", 0) or 0) + (getattr(um, "thoughts_token_count", 0) or 0)
        self.input_tokens += i
        self.output_tokens += o
        pin, pout = PRICES.get(model, (0.0, 0.0))
        self.cost_usd += i / 1e6 * pin + o / 1e6 * pout
