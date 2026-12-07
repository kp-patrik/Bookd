from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.core.feature_flags import ai_features_enabled


@dataclass(frozen=True)
class ParsedBookingRequest:
    raw_query: str
    service_terms: list[str]
    date_hint: str | None
    time_window: str | None
    location_hint: str | None
    confidence: float
    source: str


def parse_booking_request(query: str) -> ParsedBookingRequest:
    normalized = ' '.join(query.strip().split())
    lower = normalized.lower()
    terms = [term for term in ('haircut', 'beard trim', 'massage', 'facial', 'manicure', 'nails', 'beauty', 'spa') if term in lower]
    date_hint = next((term for term in ('today', 'tomorrow', 'saturday', 'sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday') if term in lower), None)
    time_window = next((term for term in ('morning', 'afternoon', 'evening') if term in lower), None)
    location_match = re.search(r'\b(?:near|in|around)\s+(?:the\s+)?([a-z][a-z -]{2,40})', lower)
    location_hint = location_match.group(1).strip() if location_match else None
    return ParsedBookingRequest(normalized, terms, date_hint, time_window, location_hint, min(0.95, 0.35 + (0.15 * len(terms)) + (0.1 if date_hint else 0) + (0.1 if time_window else 0)), 'model' if ai_features_enabled() else 'deterministic-fallback')


def summarize_reviews(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    if not reviews:
        return {'summary': 'No reviews yet.', 'pros': [], 'cons': [], 'source': 'fallback'}
    positive = sum(1 for review in reviews if int(review.get('rating', 0)) >= 4)
    negative = sum(1 for review in reviews if int(review.get('rating', 0)) <= 2)
    return {'summary': f'{positive} of {len(reviews)} recent reviews are positive.', 'pros': ['Highly rated service'] if positive else [], 'cons': ['Some clients reported a disappointing visit'] if negative else [], 'source': 'fallback'}


def business_insight(metrics: dict[str, Any]) -> dict[str, str]:
    occupancy = float(metrics.get('occupancy', 0))
    period = str(metrics.get('period', 'selected period'))
    if occupancy < 0.6:
        return {'insight': f'{period} is {round((1 - occupancy) * 100)}% open. Try an off-peak offer to fill quieter slots.', 'source': 'fallback'}
    return {'insight': f'{period} is performing well at {round(occupancy * 100)}% occupancy. Test offers only in quieter periods.', 'source': 'fallback'}
