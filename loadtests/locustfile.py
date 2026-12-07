import os
import uuid

from locust import HttpUser, between, task


class BookdUser(HttpUser):
    wait_time = between(0.2, 1.0)
    host = os.getenv('BOOKD_API_URL', 'http://localhost:8000')

    @task(5)
    def browse(self) -> None:
        self.client.get('/api/v1/discovery/businesses', name='discover businesses')

    @task(3)
    def parse_booking_request(self) -> None:
        self.client.get(
            '/api/v1/ai/booking-parse',
            params={'q': 'haircut Saturday morning near the center'},
            name='parse booking request',
        )

    @task(1)
    def protected_balance(self) -> None:
        self.client.get('/api/v1/perks/balance', name='perks balance')

    @task(1)
    def openapi_health(self) -> None:
        self.client.get('/ready', name='readiness')


class PopularSlotUser(BookdUser):
    @task
    def concurrent_slot_attempt(self) -> None:
        self.client.post(
            '/api/v1/bookings',
            json={
                'business_id': str(uuid.uuid4()),
                'location_id': str(uuid.uuid4()),
                'service_id': str(uuid.uuid4()),
                'starts_at': '2030-01-05T10:00:00Z',
                'idempotency_key': str(uuid.uuid4()),
                'hold': True,
            },
            name='popular slot attempt',
        )
