from datetime import UTC, datetime, timedelta


def test_factories_create_related_booking(db, business_factory, location_factory, staff_factory, service_factory, booking_factory):
    business = business_factory()
    location = location_factory(business=business)
    staff = staff_factory(business=business)
    service = service_factory(business=business)
    booking = booking_factory(
        business=business,
        location=location,
        staff=staff,
        starts_at=datetime.now(UTC) + timedelta(days=1),
        ends_at=datetime.now(UTC) + timedelta(days=1, minutes=30),
    )

    assert booking.business_id == business.id
    assert booking.location_id == location.id
    assert booking.staff_id == staff.id
    assert service.business_id == business.id
