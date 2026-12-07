from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    Business,
    BusinessCategory,
    Booking,
    BookingStatus,
    CategoryTaxonomy,
    HallOfFame,
    Location,
    Review,
    ReviewPhoto,
    WeeklyHighlight,
)
from app.services.cache import get_json, set_json


def current_week_start(now: datetime | None = None, timezone_name: str = 'UTC') -> date:
    current = (now or datetime.now(UTC)).astimezone(ZoneInfo(timezone_name)).date()
    return current - timedelta(days=current.weekday())


def _week_start_for_business(business: Business, now: datetime) -> date:
    return current_week_start(now, business.timezone)


def _score(
    *,
    rating: float,
    review_count: int,
    recent_reviews: int,
    completed: int,
    repeat_rate: float,
    reliability: float,
    recent_photo_reviews: int,
) -> tuple[Decimal, dict[str, object]]:
    settings = get_settings()
    bayesian = (
        (review_count / (review_count + settings.highlights_prior_weight)) * rating
        + (settings.highlights_prior_weight / (review_count + settings.highlights_prior_weight)) * settings.highlights_prior_rating
    ) / 5
    volume = min(review_count / 50, 1)
    recency = min(recent_reviews / 10, 1)
    booking_signal = min(completed / 100, 1)
    photo_signal = min(recent_photo_reviews / 5, 1)
    score = (
        bayesian * settings.highlights_weight_rating
        + volume * settings.highlights_weight_reviews
        + recency * settings.highlights_weight_recency
        + booking_signal * settings.highlights_weight_bookings
        + repeat_rate * settings.highlights_weight_repeat
        + reliability * settings.highlights_weight_reliability
        + photo_signal * 0.05
    )
    breakdown = {
        'bayesian_rating': round(bayesian * 5, 4),
        'review_count': review_count,
        'recent_reviews': recent_reviews,
        'completed_bookings': completed,
        'repeat_client_rate': round(repeat_rate, 4),
        'reliability': round(reliability, 4),
        'photo_reviews': recent_photo_reviews,
        'score': round(score, 4),
    }
    return Decimal(str(round(score, 4))), breakdown


def calculate_weekly_highlights(db: Session, week_start: date | None = None, now: datetime | None = None) -> int:
    settings = get_settings()
    if not settings.feature_weekly_highlights:
        return 0
    current = now or datetime.now(UTC)
    businesses = db.scalars(
        select(Business).where(Business.is_published.is_(True), Business.deleted_at.is_(None))
    ).all()
    taxonomies = {item.id: item for item in db.scalars(select(CategoryTaxonomy).where(CategoryTaxonomy.active.is_(True))).all()}
    written = 0
    groups: dict[tuple[object, str, date], list[tuple[Business, Decimal, dict[str, object], str]]] = {}
    for business in businesses:
        category = db.scalar(
            select(CategoryTaxonomy).join(BusinessCategory, BusinessCategory.category_id == CategoryTaxonomy.id).where(
                BusinessCategory.business_id == business.id, CategoryTaxonomy.active.is_(True)
            ).limit(1)
        )
        location = db.scalar(select(Location).where(Location.business_id == business.id, Location.deleted_at.is_(None)).order_by(Location.id).limit(1))
        if category is None or location is None or category.id not in taxonomies:
            continue
        start = current - timedelta(days=30)
        completed_rows = db.scalars(select(Booking).where(
            Booking.business_id == business.id,
            Booking.status == BookingStatus.completed,
            Booking.starts_at >= start,
            Booking.starts_at <= current,
            Booking.deleted_at.is_(None),
        )).all()
        completed_ids = [row.id for row in completed_rows]
        if not completed_ids:
            continue
        reviews = db.scalars(select(Review).where(
            Review.business_id == business.id,
            Review.booking_id.in_(completed_ids),
            Review.created_at >= start,
            Review.deleted_at.is_(None),
        )).all()
        review_count = len(reviews)
        if review_count < settings.highlights_min_reviews or len(completed_rows) < settings.highlights_min_completed_bookings:
            continue
        ratings = [review.rating for review in reviews]
        unique_clients = {row.customer_id for row in completed_rows}
        counts: dict[object, int] = {}
        for row in completed_rows:
            counts[row.customer_id] = counts.get(row.customer_id, 0) + 1
        repeat_rate = sum(count > 1 for count in counts.values()) / max(len(unique_clients), 1)
        cancelled = db.scalar(select(func.count()).select_from(Booking).where(
            Booking.business_id == business.id, Booking.status.in_([BookingStatus.cancelled, BookingStatus.no_show]),
            Booking.starts_at >= start, Booking.starts_at <= current, Booking.deleted_at.is_(None),
        )) or 0
        reliability = max(0.0, 1 - (cancelled / max(len(completed_rows) + cancelled, 1)))
        burst = len(reviews) >= 5 and (max(review.created_at for review in reviews) - min(review.created_at for review in reviews)).days < 2
        if burst:
            reliability *= 0.75
        recent_photos = db.scalar(select(func.count()).select_from(ReviewPhoto).where(ReviewPhoto.review_id.in_([review.id for review in reviews]))) or 0
        score, breakdown = _score(
            rating=sum(ratings) / len(ratings), review_count=review_count,
            recent_reviews=review_count, completed=len(completed_rows),
            repeat_rate=repeat_rate, reliability=reliability, recent_photo_reviews=recent_photos,
        )
        local_week = week_start or _week_start_for_business(business, current)
        groups.setdefault((category.id, location.city, local_week), []).append((business, score, breakdown, category.slug))
    for (category_id, city, week), rows in groups.items():
        week_dt = datetime.combine(week, time.min, tzinfo=UTC)
        db.execute(delete(WeeklyHighlight).where(WeeklyHighlight.category_id == category_id, WeeklyHighlight.city == city, WeeklyHighlight.week_start == week_dt))
        for rank, (business, score, breakdown, slug) in enumerate(sorted(rows, key=lambda row: (-row[1], str(row[0].id))), 1):
            badge = 'rising_star' if breakdown['completed_bookings'] < 25 else ('winner' if rank == 1 else 'finalist')
            db.add(WeeklyHighlight(
                category_id=category_id, city=city, week_start=week_dt, entity_type='business',
                entity_id=business.id, score=score, rank=rank, badge=badge, score_breakdown=breakdown,
            ))
            hall = db.scalar(select(HallOfFame).where(
                HallOfFame.category_id == category_id, HallOfFame.city == city,
                HallOfFame.entity_type == 'business', HallOfFame.entity_id == business.id,
            ).with_for_update())
            if hall is None:
                hall = HallOfFame(category_id=category_id, city=city, entity_type='business', entity_id=business.id, wins=0, last_week_start=week_dt, best_score=score)
                db.add(hall)
            if rank == 1 and hall.last_week_start != week_dt:
                hall.wins += 1
            hall.last_week_start, hall.best_score = week_dt, max(hall.best_score, score)
            written += 1
    db.commit()
    return written


def public_highlights(db: Session, category: str, city: str, limit: int = 10) -> dict[str, object]:
    settings = get_settings()
    week = current_week_start()
    if not settings.feature_weekly_highlights:
        return {'week_start': week.isoformat(), 'category': category, 'city': city, 'items': []}
    key = f'weekly-highlights:{category}:{city}:{week.isoformat()}:{limit}'
    cached = get_json(key)
    if cached:
        return cached
    rows = db.execute(
        select(WeeklyHighlight, Business)
        .join(CategoryTaxonomy, CategoryTaxonomy.id == WeeklyHighlight.category_id)
        .join(Business, Business.id == WeeklyHighlight.entity_id)
        .where(CategoryTaxonomy.slug == category, WeeklyHighlight.city.ilike(city), WeeklyHighlight.week_start == datetime.combine(week, time.min, tzinfo=UTC))
        .order_by(WeeklyHighlight.rank).limit(limit),
    ).all()
    result = {'week_start': week.isoformat(), 'category': category, 'city': city, 'items': [{
        'rank': highlight.rank, 'badge': highlight.badge, 'business_id': str(business.id),
        'business_name': business.name, 'rating': highlight.score_breakdown.get('bayesian_rating', 0),
        'review_count': highlight.score_breakdown.get('review_count', 0),
        'feedback_snippet': None, 'distance': None, 'next_free_slot': None,
        'from_price': None, 'perk_badge': None, 'score_breakdown': highlight.score_breakdown,
    } for highlight, business in rows]}
    set_json(key, result, 300)
    return result
