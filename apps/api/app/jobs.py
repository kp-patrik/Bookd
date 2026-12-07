from celery import Celery
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.outbox import claim_batch, mark_published, reschedule
from app.services.cache import redis_client
from app.services.highlights import calculate_weekly_highlights as calculate_highlights
from app.db.models import Booking, BookingStatus, CustomerPointsBalance, CustomerTier, DataExport, Notification, PerkLedger, Referral, Tier, Review
from app.db.models import WebhookEvent
from app.db.models import Payment, PaymentStatus
from app.services.payments import process_webhook_event
from app.services.perks import PerkEngine
from app.services.waitlist import WaitlistService
from app.services.notifications import deliver_notification
from app.services.privacy import anonymize_due_users, build_export
import stripe
import logging

logger = logging.getLogger(__name__)

celery_app = Celery('bookd', broker=get_settings().redis_url, backend=get_settings().redis_url)
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    beat_schedule={
        'publish-outbox': {'task': 'app.jobs.publish_outbox', 'schedule': 1.0},
        'expire-booking-holds': {'task': 'app.jobs.expire_booking_holds', 'schedule': 60.0},
        'send-booking-reminders': {'task': 'app.jobs.send_booking_reminders', 'schedule': 300.0},
        'match-waitlists': {'task': 'app.jobs.match_waitlists', 'schedule': 60.0},
        'daily-analytics-rollup': {'task': 'app.jobs.rollup_daily_analytics', 'schedule': 86400.0},
        'weekly-highlights': {'task': 'app.jobs.calculate_weekly_highlights', 'schedule': 604800.0},
        'reconcile-payments': {'task': 'app.jobs.reconcile_payments', 'schedule': 86400.0},
        'expire-points': {'task': 'app.jobs.expire_points', 'schedule': 86400.0},
        'anonymize-deleted-users': {'task': 'app.jobs.anonymize_deleted_users', 'schedule': 86400.0},
        'deliver-notifications': {'task': 'app.jobs.deliver_notifications', 'schedule': 30.0},
    },
)


@celery_app.task
def publish_outbox() -> dict[str, int]:
    db = SessionLocal()
    published = 0
    try:
        for event in claim_batch(db):
            try:
                business_id = event.payload.get('business_id')
                channel = f'bookd:business:{business_id}:{event.event_type}' if business_id else f'bookd:{event.event_type}'
                redis_client().publish(
                    channel,
                    __import__('json').dumps({'event_id': str(event.id), **event.payload}),
                )
                if event.event_type == 'booking.cancelled':
                    booking = db.get(Booking, event.aggregate_id)
                    if booking is not None:
                        PerkEngine(db).reverse_booking_awards(booking, 'Booking cancelled; points reversed')
                        WaitlistService(db).offer_next(booking)
                elif event.event_type == 'booking.completed':
                    booking = db.get(Booking, event.aggregate_id)
                    if booking is not None:
                        amount = sum((item.unit_price * item.quantity for item in booking.items), Decimal('0'))
                        PerkEngine(db).award_completed_booking(booking, amount)
                elif event.event_type == 'review.created':
                    review = db.get(Review, event.aggregate_id)
                    if review is not None:
                        PerkEngine(db).award_review(review)
                elif event.event_type == 'referral.completed':
                    referral = db.get(Referral, event.aggregate_id)
                    booking_id = event.payload.get('booking_id')
                    booking = db.get(Booking, booking_id) if booking_id else None
                    if referral is not None and booking is not None:
                        PerkEngine(db).award_referral(referral, booking)
                mark_published(event)
                published += 1
            except Exception:
                reschedule(event)
        db.commit()
        return {'published': published}
    finally:
        db.close()


@celery_app.task
def expire_booking_holds() -> dict[str, int]:
    db = SessionLocal()
    try:
        result = db.execute(
            select(Booking)
            .where(
                Booking.status == BookingStatus.held,
                Booking.hold_expires_at <= datetime.now(UTC),
                Booking.hold_expires_at.is_not(None),
            )
            .with_for_update(skip_locked=True)
        )
        expired = 0
        for booking in result.scalars():
            booking.status = BookingStatus.expired
            booking.hold_expires_at = None
            expired += 1
        db.commit()
        return {'expired': expired}
    finally:
        db.close()


@celery_app.task
def send_booking_reminders() -> dict[str, int]:
    db = SessionLocal()
    now = datetime.now(UTC)
    created = 0
    try:
        windows = ((24, 'booking_reminder_24h', 'Your appointment is tomorrow'), (2, 'booking_reminder_2h', 'Your appointment is in 2 hours'))
        for hours, kind, title in windows:
            start, end = now + timedelta(hours=hours) - timedelta(minutes=5), now + timedelta(hours=hours) + timedelta(minutes=5)
            bookings = db.scalars(select(Booking).where(
                Booking.status == BookingStatus.confirmed,
                Booking.starts_at >= start,
                Booking.starts_at < end,
            )).all()
            for booking in bookings:
                key = f'{kind}:{booking.id}'
                if db.scalar(select(Notification.id).where(Notification.delivery_key == key)) is None:
                    db.add(Notification(
                        user_id=booking.customer_id,
                        notification_type='booking_reminder',
                        title=title,
                        body=f'Your Bookd appointment starts at {booking.starts_at.isoformat()}.',
                        data={'booking_id': str(booking.id), 'deep_link': f'bookd://booking/{booking.id}'},
                        delivery_key=key,
                    ))
                    created += 1
        review_start, review_end = now - timedelta(hours=2) - timedelta(minutes=5), now - timedelta(hours=2) + timedelta(minutes=5)
        visits = db.scalars(select(Booking).where(Booking.status == BookingStatus.completed, Booking.ends_at >= review_start, Booking.ends_at < review_end)).all()
        for booking in visits:
            key = f'review-request:{booking.id}'
            if db.scalar(select(Notification.id).where(Notification.delivery_key == key)) is None:
                db.add(Notification(
                    user_id=booking.customer_id,
                    notification_type='review_request',
                    title='How was your visit?',
                    body='Share your feedback with the Bookd community.',
                    data={'booking_id': str(booking.id), 'deep_link': f'bookd://review/{booking.id}'},
                    delivery_key=key,
                ))
                created += 1
        db.commit()
        return {'created': created}
    finally:
        db.close()


@celery_app.task
def deliver_notifications() -> dict[str, int]:
    db = SessionLocal()
    delivered = 0
    try:
        notifications = db.scalars(select(Notification).where(Notification.sent_at.is_(None)).order_by(Notification.created_at).limit(100).with_for_update(skip_locked=True)).all()
        for notification in notifications:
            delivered += deliver_notification(db, notification)
        db.commit()
        return {'delivered': delivered}
    finally:
        db.close()


@celery_app.task
def build_data_export(export_id: str) -> dict[str, str]:
    db = SessionLocal()
    try:
        export = build_export(db, UUID(export_id))
        if export is None:
            return {'status': 'missing'}
        db.commit()
        return {'status': export.status}
    except Exception:
        db.rollback()
        export = db.get(DataExport, UUID(export_id))
        if export is not None:
            export.status = 'failed'
            export.failed_at = datetime.now(UTC)
            db.commit()
        raise
    finally:
        db.close()


@celery_app.task
def anonymize_deleted_users() -> dict[str, int]:
    db = SessionLocal()
    try:
        count = anonymize_due_users(db)
        db.commit()
        return {'anonymized': count}
    finally:
        db.close()


@celery_app.task
def match_waitlists() -> dict[str, int]:
    db = SessionLocal()
    try:
        matched = WaitlistService(db).expire_and_offer_next(datetime.now(UTC))
        db.commit()
        return {'matched': matched}
    finally:
        db.close()


@celery_app.task
def run_win_back_campaigns() -> dict[str, int]:
    return {'queued': 0}


@celery_app.task
def expire_points() -> dict[str, int]:
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        expired = PerkEngine(db).expire_points(now)
        warned = 0
        for award in db.scalars(select(PerkLedger).where(
            PerkLedger.points > 0,
            PerkLedger.expired_at.is_(None),
            PerkLedger.expires_at > now,
            PerkLedger.expires_at <= now + timedelta(days=30),
        )):
            already_warned = db.scalar(select(Notification.id).where(
                Notification.user_id == award.customer_id,
                Notification.notification_type == 'perk_expiry_warning',
                Notification.data['ledger_id'].as_string() == str(award.id),
            ))
            if already_warned is None:
                db.add(Notification(
                    user_id=award.customer_id,
                    notification_type='perk_expiry_warning',
                    title='Points expiring soon',
                    body=f'{award.points} points expire in 30 days.',
                    data={'ledger_id': str(award.id), 'expires_at': award.expires_at.isoformat()},
                ))
                warned += 1
        for customer_id in db.scalars(select(CustomerPointsBalance.customer_id)):
            points = PerkEngine(db)._locked_balance(customer_id)
            businesses = db.scalars(select(PerkLedger.business_id).where(
                PerkLedger.customer_id == customer_id,
            ).distinct()).all()
            for business_id in businesses:
                tier = db.scalar(select(Tier).where(
                    Tier.business_id == business_id,
                    Tier.minimum_points <= points,
                ).order_by(Tier.minimum_points.desc()))
                current = db.scalar(select(CustomerTier).where(
                    CustomerTier.customer_id == customer_id,
                    CustomerTier.business_id == business_id,
                ))
                if current is None:
                    db.add(CustomerTier(customer_id=customer_id, business_id=business_id, tier_id=tier.id if tier else None, points=points))
                else:
                    current.tier_id = tier.id if tier else None
                    current.points = points
        db.commit()
        return {'expired': expired, 'warned': warned}
    finally:
        db.close()


@celery_app.task
def rollup_daily_analytics() -> dict[str, int]:
    return {'businesses': 0}


@celery_app.task
def calculate_weekly_highlights() -> dict[str, int]:
    db = SessionLocal()
    try:
        return {'written': calculate_highlights(db)}
    finally:
        db.close()


@celery_app.task
def process_stripe_webhook(event_id: str) -> dict[str, str]:
    db = SessionLocal()
    event = None
    try:
        event = db.get(WebhookEvent, event_id)
        if event is None or event.processed_at is not None:
            return {'status': 'ignored'}
        process_webhook_event(db, event)
        db.commit()
        return {'status': 'processed'}
    except Exception:
        db.rollback()
        if event is not None:
            event.failed_at = datetime.now(UTC)
            db.commit()
        raise
    finally:
        db.close()


@celery_app.task
def reconcile_payments() -> dict[str, int]:
    settings = get_settings()
    if not settings.stripe_secret_key:
        return {'checked': 0, 'discrepancies': 0}
    stripe.api_key = settings.stripe_secret_key
    db = SessionLocal()
    checked = 0
    discrepancies = 0
    try:
        for payment in db.scalars(select(Payment).where(Payment.provider == 'stripe')):
            checked += 1
            try:
                intent = stripe.PaymentIntent.retrieve(payment.provider_payment_id)
            except stripe.StripeError as exc:
                discrepancies += 1
                logger.error('payment_reconciliation_provider_error', extra={'payment_id': str(payment.id), 'error': str(exc)})
                continue
            provider_status = PaymentStatus.succeeded if intent.status == 'succeeded' else (
                PaymentStatus.requires_payment if intent.status in {'requires_payment_method', 'requires_action', 'processing'} else
                PaymentStatus.failed if intent.status == 'canceled' else payment.status
            )
            if intent.amount != payment.amount_minor or provider_status != payment.status:
                discrepancies += 1
                logger.error(
                    'payment_reconciliation_discrepancy',
                    extra={
                        'payment_id': str(payment.id),
                        'provider_amount_minor': intent.amount,
                        'recorded_amount_minor': payment.amount_minor,
                        'provider_status': provider_status.value,
                        'recorded_status': payment.status.value,
                    },
                )
        return {'checked': checked, 'discrepancies': discrepancies}
    finally:
        db.close()
