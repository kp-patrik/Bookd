# Smart waitlist

When a booking is cancelled, `WaitlistService.offer_next` finds active entries for the same business, location, and service. Specialist preferences and requested time windows are checked against the released slot.

Candidates are ranked by:

1. The highest tier threshold reached for that business, based on the customer's ledger balance.
2. The earliest waitlist `created_at` timestamp.

The selected entry is changed to `offered`, receives a ten-minute `claim_expires_at`, and gets a `waitlist_claim` notification in the same database transaction. The cancellation route locks the booking row first, and candidate selection uses `FOR UPDATE SKIP LOCKED`.

Claiming locks the offered waitlist row and creates the confirmed booking in the same transaction. The booking exclusion constraint is the final guard against two claims for one specialist/time range; a conflicting claim returns a conflict response.

The `match_waitlists` Celery task expires unclaimed offers and advances the released slot to the next waiting candidate. The expired candidate is not immediately re-offered, preventing an unclaimed offer from looping back to the same person.
