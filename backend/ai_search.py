import json
import os
from typing import Literal, Optional

import requests
from pydantic import BaseModel, Field, ValidationError


class SearchFilters(BaseModel):
    keyword: Optional[str] = None
    max_price: Optional[float] = Field(default=None, gt=0)
    sort: Optional[Literal["price_asc", "price_desc"]] = None
    in_stock_only: bool = False


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"


def parse_search_query(query: str) -> tuple[SearchFilters, bool]:
    """Convert natural-language search text into validated filters via Gemini, with keyword fallback."""
    cleaned_query = query.strip()
    fallback = SearchFilters(keyword=cleaned_query or None)

    api_key = os.getenv("AI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return fallback, False

    prompt = (
        "Convert this grocery search query into JSON with exact keys:\n"
        '- "keyword": short product keyword (e.g. "milk", "oil", "atta", "salt", "maggi", "butter", "bread", "curd", "tea", "rice") or null\n'
        '- "max_price": number in INR if a price cap is mentioned, else null\n'
        '- "sort": "price_asc" if cheapest/lowest/budget is implied, "price_desc" if highest/expensive, else null\n'
        '- "in_stock_only": boolean, true if user asks for available/in-stock items, else false\n'
        f'Query: "{cleaned_query}"'
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0,
        },
    }

    try:
        response = requests.post(
            GEMINI_URL,
            params={"key": api_key},
            json=payload,
            timeout=8,
        )
        response.raise_for_status()
        body = response.json()
        raw_text = body["candidates"][0]["content"]["parts"][0]["text"].strip()

        # Strip optional markdown code fences if present
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").removeprefix("json").strip()

        parsed = json.loads(raw_text)
        filters = SearchFilters.model_validate(parsed)
        return filters, True
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError, ValidationError):
        return fallback, False
