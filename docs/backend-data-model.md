# Bookd backend data model

The API schema is defined in [`apps/api/app/db/models.py`](../apps/api/app/db/models.py) and is applied with Alembic:

```powershell
Set-Location D:\Coding\Bookd\apps\api
alembic upgrade head
```

## Booking integrity

- Every entity uses a UUID primary key and UTC `created_at`/`updated_at` timestamps.
- Customer-facing records that may be removed use `deleted_at` soft deletion.
- `bookings.idempotency_key` makes create, reschedule, and payment workflows safe to retry.
- `bookings.hold_expires_at` represents the five-minute checkout hold. Expired holds must be transitioned to `expired` by the API worker before availability is returned.
- PostgreSQL `btree_gist` plus `excl_staff_booking_overlap` prevents overlapping held, pending, or confirmed bookings for the same specialist. The half-open range allows a booking to end exactly when the next one starts.
- An “Any available” booking must be resolved to a concrete staff member inside the same transaction before insert. This keeps it covered by the exclusion constraint.
- Availability is derived from business hours and staff schedules, subtracting time off and booking ranges expanded by each service buffer. Availability reads should run in a transaction with the selected staff row locked before creating the booking.
- `perk_ledger` is append-only. Current points are calculated from the ledger, and redemptions are represented as negative transactions rather than updates.

The initial migration creates the PostgreSQL extension and all tables in dependency order through SQLAlchemy metadata. Future migrations should use explicit `op` operations for incremental changes.
