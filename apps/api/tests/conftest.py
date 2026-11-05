from collections.abc import Iterator
from decimal import Decimal
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

os.environ.setdefault('DATABASE_URL', 'postgresql+psycopg://postgres@127.0.0.1:5432/bookd')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/0')
os.environ.setdefault('PGPASSWORD', 'postgres')

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Business, Booking, BookingStatus, Location, Service, Staff, User, UserRole
from app.db.session import SessionLocal, engine


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
        session.rollback()


def create_user(db: Session, **overrides: Any) -> User:
    user = User(
        email=overrides.pop('email', f'{uuid4()}@example.com'),
        first_name=overrides.pop('first_name', 'Test'),
        last_name=overrides.pop('last_name', 'User'),
        role=overrides.pop('role', UserRole.customer),
        **overrides,
    )
    db.add(user)
    db.flush()
    return user


def create_business(db: Session, **overrides: Any) -> Business:
    owner = overrides.pop('owner', None) or create_user(db, role=UserRole.owner)
    business = Business(
        owner_id=owner.id,
        name=overrides.pop('name', 'Test Business'),
        slug=overrides.pop('slug', str(uuid4())),
        **overrides,
    )
    db.add(business)
    db.flush()
    return business


@pytest.fixture
def postgres_connection() -> Iterator[None]:
    with engine.connect() as connection:
        connection.execute(text('SELECT 1'))
    yield


@pytest.fixture
def user_factory(db: Session):
    return lambda **overrides: create_user(db, **overrides)


@pytest.fixture
def business_factory(db: Session, user_factory):
    def create(**overrides: Any) -> Business:
        return create_business(db, **overrides)

    return create


@pytest.fixture
def location_factory(db: Session, business_factory):
    def create(**overrides: Any) -> Location:
        business = overrides.pop('business', None) or create_business(db)
        location = Location(
            business_id=business.id,
            name=overrides.pop('name', 'Main location'),
            address_line1=overrides.pop('address_line1', '1 Test Street'),
            city=overrides.pop('city', 'Amsterdam'),
            postal_code=overrides.pop('postal_code', '1000AA'),
            country_code=overrides.pop('country_code', 'NL'),
            **overrides,
        )
        db.add(location)
        db.flush()
        return location

    return create


@pytest.fixture
def staff_factory(db: Session, business_factory):
    def create(**overrides: Any) -> Staff:
        business = overrides.pop('business', None) or create_business(db)
        user = overrides.pop('user', None) or create_user(db, role=UserRole.staff)
        staff = Staff(
            business_id=business.id,
            user_id=user.id,
            display_name=overrides.pop('display_name', 'Alex Staff'),
            **overrides,
        )
        db.add(staff)
        db.flush()
        return staff

    return create


@pytest.fixture
def service_factory(db: Session, business_factory):
    def create(**overrides: Any) -> Service:
        business = overrides.pop('business', None) or create_business(db)
        service = Service(
            business_id=business.id,
            name=overrides.pop('name', 'Test service'),
            duration_minutes=overrides.pop('duration_minutes', 30),
            price=overrides.pop('price', Decimal('25.00')),
            **overrides,
        )
        db.add(service)
        db.flush()
        return service

    return create


@pytest.fixture
def booking_factory(db: Session, business_factory, location_factory, user_factory, staff_factory):
    def create(**overrides: Any) -> Booking:
        business = overrides.pop('business', None) or create_business(db)
        location = overrides.pop('location', None) or location_factory(business=business)
        customer = overrides.pop('customer', None) or create_user(db)
        staff = overrides.pop('staff', None) or staff_factory(business=business)
        booking = Booking(
            business_id=business.id,
            location_id=location.id,
            customer_id=customer.id,
            staff_id=staff.id,
            status=overrides.pop('status', BookingStatus.confirmed),
            starts_at=overrides.pop('starts_at', datetime.now(UTC) + timedelta(days=1)),
            ends_at=overrides.pop('ends_at', datetime.now(UTC) + timedelta(days=1, minutes=30)),
            idempotency_key=overrides.pop('idempotency_key', str(uuid4())),
            **overrides,
        )
        db.add(booking)
        db.flush()
        return booking

    return create
