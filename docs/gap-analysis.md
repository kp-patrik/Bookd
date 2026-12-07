# Bookd gap analysis

Date: 2026-11-05

## Audit scope and method

This is a read-only comparison of the source tree against the requested checklist. I inspected the mobile route screens, dashboard application, API routes and services, SQLAlchemy models, Alembic migrations, shared packages, Docker/CI, existing documentation, and load-test/E2E files. Generated directories such as `node_modules`, `dist`, and build caches were excluded from behavior findings.

The requested repository instruction file does not exist: `.github/copilot-instructions.md`. No repository-specific instructions were available.

Status meanings:

- **Done**: the behavior is implemented in the inspected source and has a meaningful path toward runtime use.
- **Partial**: a screen, model, placeholder, or happy path exists, but important behavior, persistence, authorization, error handling, or integration is incomplete.
- **Missing**: no functional implementation was found.

Risk levels:

- **Critical**: could cause unauthorized access, money loss, destructive data loss, or incorrect booking integrity.
- **High**: likely material security, operational, compliance, or user-trust failure.
- **Medium**: important product correctness or reliability gap.
- **Low**: polish, coverage, or maintainability gap with limited immediate harm.

## 10 most dangerous gaps

| # | Gap | Status | Risk | Evidence |
|---:|---|---|---|---|
| 1 | Stripe payment webhook accepts any JSON and does not verify a Stripe signature or mutate a verified payment state. Deposit intent and refunds are placeholders. | Missing | **Critical** | `apps/api/app/api/routes/payments.py` |
| 2 | Refresh tokens are not rotated, stored, revoked, or invalidated by logout. A copied refresh token remains usable for up to 30 days. OTP verification and Apple/Google authentication are also placeholders. | Partial | **Critical** | `apps/api/app/api/routes/auth.py`, `apps/api/app/core/security.py` |
| 3 | Availability generation returns `slots: []`; booking creation does not validate location ownership, working hours, time off, or a selected specialist when “Any available” is used. Unassigned bookings are not protected by the staff exclusion constraint. | Partial | **Critical** | `apps/api/app/api/routes/bookings.py`, `apps/api/app/db/models.py` |
| 4 | Cancellation/reschedule does not apply deposit/card-hold refund rules, cancellation windows, payment state changes, or an atomic outbox event. The mobile cancellation button is non-functional. | Partial | **Critical** | `apps/api/app/api/routes/bookings.py`, `apps/api/app/api/routes/payments.py`, `apps/mobile/app/bookings.tsx` |
| 5 | Several business-admin endpoints return hard-coded empty data and lack authentication dependencies: calendar, clients, analytics, and campaigns. | Partial | **Critical** | `apps/api/app/api/routes/admin.py` |
| 6 | Account export/deletion is only static mobile UI. There are no API routes, authorization checks, jobs, retention rules, confirmation flow, or deletion audit trail. | Partial | **High** | `apps/mobile/app/privacy.tsx`, `apps/api/app/db/models.py` |
| 7 | Perk redemption calculates balance without a row lock or idempotency key, so concurrent redemptions can overspend points; `balance_after` is not a reliable concurrency-safe ledger balance. | Partial | **High** | `apps/api/app/api/routes/perks.py`, `apps/api/app/services/perks.py` |
| 8 | Notification preferences are local component state; Expo push registration/delivery is not wired, and reminder/hold-expiry jobs return zero without performing work. | Partial | **High** | `apps/mobile/app/notifications.tsx`, `apps/api/app/jobs.py`, `apps/api/app/db/models.py` |
| 9 | Waitlist matching/claim exists, but joining does not validate business/location/service relationships, notifications are only database rows, and claim has no idempotency/outbox integration or payment handling. | Partial | **High** | `apps/api/app/api/routes/waitlist.py`, `apps/api/app/services/waitlist.py` |
| 10 | The weekly-highlights migration and service exist, but the feature is disabled, no businesses are assigned to taxonomy categories, the scorer is not Bayesian/recency/fairness based as specified, and the mobile card uses a score as if it were a rating. | Partial | **High** | `apps/api/app/services/highlights.py`, `apps/api/alembic/versions/0008_weekly_highlights.py`, `apps/mobile/app/index.tsx` |

## Mobile app: screens, buttons, and states

| Screen / file | Buttons and actions found | State coverage | Status | Risk |
|---|---|---|---|---|
| Home / `apps/mobile/app/index.tsx` | Location, profile, search, category chips, filters, business cards, perks, rebook, map, perks, waitlist, profile, gallery | Local search/filter state; no API loading/error/offline state for discovery; highlights silently disappear on fetch failure | Partial | Medium |
| Business profile / `apps/mobile/app/business.tsx` | Book buttons, service rows, specialist display, tabs rendered as text | No tab switching, API loading/error/empty/offline states, real photo carousel, real reviews, or live availability | Partial | High |
| Four-step booking / `apps/mobile/app/booking.tsx` | Service selection, party counter, specialist selection, date chips, time slots, Back, Continue, Review booking, sign-in | Local defaults and 5-minute display countdown; no loading, slot refresh, slot-taken, API error, offline, payment failure, or hold-expiry recovery; selected choices are not submitted to API | Partial | **Critical** |
| Confirmation / `apps/mobile/app/confirm.tsx` | Cancel, Confirm booking | Animation and haptic only; confirm is local navigation, no API/payment/calendar operation, no failure/retry state | Partial | High |
| Auth / `apps/mobile/app/auth.tsx` | Apple, Google, Send OTP, Continue as guest | Apple/Google/OTP buttons do not call auth APIs; no validation, loading, wrong-code, rate-limit, or error state | Partial | Critical |
| My bookings / `apps/mobile/app/bookings.tsx` | Upcoming/Past tabs, Reschedule, Directions, Message, Cancel, Pause, Skip next, Rebook | Query retry/offline banner exists; displayed cards are hard-coded, actions except reschedule/rebook do not execute, no empty/loading state despite translation keys | Partial | High |
| Waitlist / `apps/mobile/app/waitlist.tsx` | Time chips, specialist selector visual, Join waitlist, View my bookings | Local joined state only; no API request, loading/error/offline state, claim screen, expiry countdown, or push deep link | Partial | High |
| Perks / `apps/mobile/app/perks.tsx` | Redeem, referrals, memberships | Static balance/rules/rewards; no API loading/error/offline state and Redeem is non-functional | Partial | High |
| Referral / `apps/mobile/app/referral.tsx` | Copy code, Share invite link, Back | Static code/progress; copy/share buttons are non-functional; no referral validation/error state | Partial | Medium |
| Membership / `apps/mobile/app/membership.tsx` | Subscribe, Choose plan, Pause, Cancel, Back | Local subscribed state; no payment/subscription API, failure, renewal, cancellation policy, or offline state | Partial | Critical |
| Profile / `apps/mobile/app/profile.tsx` | Account rows, notification/privacy/support/legal/theme/language rows | Navigation exists for some rows; language row has no action; personal/payment/favorites are static; no loading/error state | Partial | Medium |
| Settings / `apps/mobile/app/settings.tsx` | Dark, Light, System, Back home | Runtime theme preference persists and system changes are observed; no language or notification settings here; web app config advertises light user interface only | Partial | Low |
| Location / `apps/mobile/app/location.tsx` | Use location, manual submit, Not now | Visual/manual navigation only; no permission request, geocoding, denied/error/offline state, or persisted city | Partial | Medium |
| Map / `apps/mobile/app/map.tsx` | Map result card | Static mock map and one result; no map provider, location error, loading, empty, filters, or real pins | Partial | Medium |
| Notifications / `apps/mobile/app/notifications.tsx` | Four switches | Local state only; no persistence, permission state, provider registration, loading/error, or server synchronization | Partial | High |
| Privacy / `apps/mobile/app/privacy.tsx` | Request export, Request deletion | Static buttons; no API, confirmation, pending, success, failure, authentication, retention, or active-booking resolution flow | Partial | High |
| Legal / `apps/mobile/app/legal.tsx` | Four policy rows | Rows do not open policy content; no localization or version/consent tracking | Partial | Medium |
| Support / `apps/mobile/app/support.tsx` | Start chat, FAQ rows, email display | Chat and FAQ actions are non-functional; no loading/error/offline state | Partial | Medium |
| Component gallery / `apps/mobile/app/components.tsx` | Visual samples only | Includes a visual error/empty sample but not interactive component states, accessibility checks, or translated variants | Partial | Low |
| Root layout / `apps/mobile/app/_layout.tsx` | Router stack | Theme, reduced motion, and QueryClient providers exist; no auth/session gate, global error boundary, network detector, or global offline banner | Partial | High |

### Mobile common button/state audit

| Area | Status | Risk | Evidence |
|---|---|---|---|
| Primary/secondary/ghost/destructive/loading button variants | Partial; screens use ad-hoc `Pressable` styles and no shared button component | Medium | `apps/mobile/app/components.tsx`, all mobile screens |
| Disabled/loading states | Missing on most network-looking actions | High | `apps/mobile/app/auth.tsx`, `booking.tsx`, `waitlist.tsx`, `perks.tsx` |
| Empty states | Gallery sample only; bookings and discovery do not render real empty API results | Medium | `apps/mobile/app/components.tsx`, `bookings.tsx`, `index.tsx` |
| Error states | Bookings retry banner exists; most screens silently use static content | High | `apps/mobile/app/bookings.tsx`, `src/useBookings.ts` |
| Offline states | Bookings cache/banner exists; mutations have no offline queue or guard | High | `apps/mobile/src/query.ts`, `apps/mobile/src/useBookings.ts` |
| Accessibility labels/focus order | Some bookings labels/roles exist; most controls lack labels, headings, state descriptions, and focus review | High | `apps/mobile/app/bookings.tsx`, other mobile screens |
| i18n | Small English/Romanian booking dictionary exists, but most visible strings are hard-coded English and the profile language control is inert | High | `apps/mobile/src/i18n.ts`, all mobile screens |
| Dark/light design tokens | Runtime theme provider and semantic tokens exist; coverage is not universal and some styles use literal colors | Medium | `apps/mobile/src/ThemeProvider.tsx`, `apps/mobile/src/theme.ts`, `apps/mobile/app/confirm.tsx` |

## Dashboard: views, buttons, and states

| View / file | Buttons and actions found | State coverage | Status | Risk |
|---|---|---|---|---|
| Overview | Open calendar, setup progress, new booking, attention cards, create perk, revenue range select | Static metrics/appointments/insights; no API loading/error/empty/offline states | Partial | High |
| Calendar | Day/Week/Month, previous/Today/next, Block time, appointment modal, Open client, Move booking | Day grid and modal are local; Week/Month do not change layout, navigation/block/move/client actions are inert, no drag/drop or real data | Partial | High |
| Setup wizard | Step buttons, setup progress | Local step selection; no persistence, validation, upload, import, sync, loading/error state | Partial | Medium |
| Services & pricing | Rendered through generic data table | Static generic rows; no CRUD, pricing/buffer/off-peak editor, validation, or API state | Partial | High |
| Staff | Generic data table | No schedules, breaks, vacations, roles, CRUD, or API state | Partial | High |
| Clients | Generic data table | No CRM history/notes/preferences/no-show/LTV/tags/search; API returns empty static response | Partial | High |
| Marketing | Generic data table | No campaigns, win-back/birthday/empty-slot execution; API returns empty list | Partial | Medium |
| Perks & memberships | Rule form/add rule and static cards | Local rule creation only; no backend sync, membership lifecycle, loading/error state | Partial | High |
| Analytics | Static metrics/charts | No real query, date filters, export, loading/error/empty states, or rollups | Partial | High |
| Reviews | Generic data table | No read/reply/report workflow in dashboard; backend reply lacks business authorization | Partial | High |
| Best this week / `HighlightsView` | Category chips | Static rank/score/tips and feature-flag label; no API, city selector, score breakdown data, historical winners, or badge sharing | Partial | High |
| Settings | Payment checkboxes, copy link, widget, notification checkboxes | Local controls only; no persistence, provider setup, roles, public-page/SEO/widget generation | Partial | High |
| Component gallery / `apps/dashboard/src/components` | Storybook foundation and visual components | No complete interaction/error/loading/accessibility matrix confirmed | Partial | Low |
| Dashboard shell | Sidebar/mobile nav, view switching, generic Button | Local view state; no auth/role guard, API session, global error boundary, or offline indicator | Partial | Critical |

## Booking flow and edge cases

| Checklist item | Status | File path(s) | Risk |
|---|---|---|---|
| Four-step services/specialist/date-time/review flow | Partial | `apps/mobile/app/booking.tsx` | High |
| Smart defaults and party size | Partial; local defaults and counter exist, but no returning-user data or service-per-person model | `apps/mobile/app/booking.tsx`, `apps/api/app/api/schemas.py` | Medium |
| Five-minute hold | Partial; server creates a held row and client displays a local timer | `apps/api/app/api/routes/bookings.py`, `apps/mobile/app/booking.tsx` | Critical |
| Hold expiry cleanup | Missing; Celery `expire_booking_holds` always returns zero | `apps/api/app/jobs.py` | Critical |
| Confirm after hold expiry | Partial; endpoint rejects expired hold, but client has no recovery UI | `apps/api/app/api/routes/bookings.py`, `apps/mobile/app/booking.tsx` | High |
| Slot taken conflict | Partial; PostgreSQL exclusion catches some staff overlaps and maps `IntegrityError` to conflict | `apps/api/app/db/models.py`, `apps/api/app/api/routes/bookings.py` | Critical |
| Any-specialist availability | Missing; availability is empty and no staff assignment is generated | `apps/api/app/api/routes/bookings.py` | Critical |
| Working hours/staff schedules/time off/buffers | Partial data model, missing calculation | `apps/api/app/db/models.py`, `apps/api/app/api/routes/bookings.py` | Critical |
| Offline booking mutation behavior | Missing; only bookings read caching exists, no mutation queue or clear mutation guard | `apps/mobile/src/query.ts`, `apps/mobile/src/useBookings.ts` | High |
| Payment failure during confirmation | Missing; payment integration is placeholder | `apps/api/app/api/routes/payments.py`, `apps/mobile/app/confirm.tsx` | Critical |
| Add to Calendar | Missing; button has no action | `apps/mobile/app/booking.tsx` | Medium |
| Booking API idempotency | Partial; create checks a booking key, but other writes do not consistently use idempotency records | `apps/api/app/api/routes/bookings.py`, `apps/api/app/services/reliability.py` | Critical |

## Cancel, reschedule, and rebook rules

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Cancel endpoint ownership/terminal-state checks | Partial | `apps/api/app/api/routes/bookings.py` | High |
| Cancellation window and plain-language refund rule | Missing in API; static copy only in mobile | `apps/api/app/api/routes/bookings.py`, `apps/mobile/app/bookings.tsx` | Critical |
| Deposit/card hold refund | Missing | `apps/api/app/api/routes/payments.py` | Critical |
| Waitlist offer after cancellation | Partial; service is called, but no payment/outbox/push integration | `apps/api/app/api/routes/bookings.py`, `apps/api/app/services/waitlist.py` | High |
| Reschedule conflict check | Partial; exclusion catches some conflicts, but no policy/payment/hold/idempotency | `apps/api/app/api/routes/bookings.py` | High |
| Reschedule UI | Partial; routes to a new booking flow rather than operating on the existing booking | `apps/mobile/app/bookings.tsx` | High |
| Rebook | Partial; API route exists, UI routes to a generic booking flow | `apps/api/app/api/routes/bookings.py`, `apps/mobile/app/bookings.tsx` | Medium |

## Waitlist claim

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Join/leave/list endpoints | Partial; authenticated customer scope exists, relationship validation is missing | `apps/api/app/api/routes/waitlist.py` | High |
| Match by service/date/time/specialist | Done for the implemented fields | `apps/api/app/services/waitlist.py` | Medium |
| Tier and waiting-time ranking | Partial; tier points are used, waiting time is only a secondary sort | `apps/api/app/services/waitlist.py` | Medium |
| Ten-minute claim window | Done in service logic | `apps/api/app/services/waitlist.py` | Medium |
| Race-safe claim | Partial; row lock and exclusion constraint are present, but no idempotency response/event | `apps/api/app/services/waitlist.py` | High |
| Cascade after expiry | Partial; worker path exists, but notification delivery and reliable event handling are absent | `apps/api/app/services/waitlist.py`, `apps/api/app/jobs.py` | High |
| Push “Claim” action | Missing; only a database Notification row is created | `apps/api/app/services/waitlist.py` | High |

## Perks ledger and reversals

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Append-only ledger model | Done in model/service design | `apps/api/app/db/models.py`, `apps/api/app/services/perks.py` | Medium |
| Balance derived from ledger | Done for read endpoint | `apps/api/app/api/routes/perks.py` | Medium |
| Configurable business rules | Partial; CRUD and engine exist, but dashboard is local and not all rule types are surfaced | `apps/api/app/api/routes/perks.py`, `apps/dashboard/src/App.tsx` | High |
| Completed-booking award gate | Done in engine | `apps/api/app/services/perks.py` | Medium |
| Early booking/off-peak/streak/review/referral logic | Partial; several calculations exist, but review/referral endpoints do not invoke awards consistently and recent/repeat safeguards are incomplete | `apps/api/app/services/perks.py`, `apps/api/app/api/routes/reviews.py` | High |
| Cancellation/no-show reversal | Partial; reversal service is called for cancellation/no-show, but concurrency and event coverage are incomplete | `apps/api/app/services/perks.py`, `apps/api/app/api/routes/bookings.py` | High |
| Redemption race safety/idempotency | Missing | `apps/api/app/api/routes/perks.py` | High |
| Points expiry | Missing; Celery task returns zero | `apps/api/app/jobs.py` | Medium |

## Notifications

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Notification model | Done | `apps/api/app/db/models.py` | Low |
| Notification preferences model/API | Partial; model exists, mobile switches are local, no preference routes | `apps/api/app/db/models.py`, `apps/mobile/app/notifications.tsx` | High |
| Expo push device registration | Missing | `apps/api/app/db/models.py`, mobile app | High |
| Booking reminders | Missing; scheduled task is a zero-result placeholder | `apps/api/app/jobs.py` | High |
| Hold expiry notifications | Missing | `apps/api/app/jobs.py` | High |
| Waitlist claim notifications | Partial; database row only, no provider delivery/deep link | `apps/api/app/services/waitlist.py` | High |
| Email/SMS provider interfaces | Missing as functional integrations | `apps/api/app/jobs.py`, `apps/api/app/core/config.py` | Medium |

## Best of the Week

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| 13-category taxonomy | Done and live at migration head `0008` | `apps/api/alembic/versions/0008_weekly_highlights.py`, `packages/shared-types/src/index.ts` | Low |
| Feature flag | Partial; configuration flag exists and defaults off, but mobile does not explicitly gate rendering before querying | `apps/api/app/core/config.py`, `apps/mobile/app/index.tsx` | Medium |
| Weekly table/cache/endpoint | Partial; schema, endpoint, Redis cache, and scheduled task exist | `apps/api/app/db/models.py`, `apps/api/app/services/highlights.py`, `apps/api/app/api/routes/discovery.py`, `apps/api/app/jobs.py` | High |
| Bayesian/recency/fairness score | Missing; current score is simple rating/review/completed-booking weighting | `apps/api/app/services/highlights.py` | High |
| Verified completed-booking reviews and anti-gaming | Missing | `apps/api/app/services/highlights.py`, `apps/api/app/db/models.py` | High |
| Specialist rankings/Rising star/Hall of fame | Missing | `apps/api/app/services/highlights.py`, `apps/api/app/db/models.py` | Medium |
| Mobile ranked cards with required fields | Partial; rank/name/score/badge exist, but photos, specialist, review count/snippet, distance, next slot, price, and real Book semantics are absent | `apps/mobile/app/index.tsx` | Medium |
| Dashboard score breakdown/history/shareable badge | Partial; static mock view only | `apps/dashboard/src/App.tsx` | Medium |
| Live data population | Missing in current database; taxonomy has 13 rows but no business-category assignments/highlights | Live database, `apps/api/alembic/versions/0008_weekly_highlights.py` | High |

## Admin console

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Responsive dashboard shell/navigation | Partial | `apps/dashboard/src/App.tsx` | Medium |
| Business/service/staff reads | Partial; owner-scoped read routes exist | `apps/api/app/api/routes/admin.py` | High |
| Calendar day/week/month | Partial; visual day grid only | `apps/dashboard/src/App.tsx` | High |
| Drag/drop, block time, add booking, move booking | Missing/non-functional | `apps/dashboard/src/App.tsx` | High |
| Setup wizard | Partial visual local stepper | `apps/dashboard/src/App.tsx` | Medium |
| Services/pricing/staff CRUD | Missing | `apps/api/app/api/routes/admin.py`, `apps/dashboard/src/App.tsx` | High |
| CRM clients | Missing; API is unauthenticated static empty response | `apps/api/app/api/routes/admin.py` | Critical |
| Marketing/campaigns | Missing | `apps/api/app/api/routes/admin.py`, `apps/dashboard/src/App.tsx` | Medium |
| Perks/membership administration | Partial | `apps/api/app/api/routes/perks.py`, `apps/dashboard/src/App.tsx` | High |
| Analytics | Missing; static dashboard and empty API | `apps/api/app/api/routes/admin.py`, `apps/dashboard/src/App.tsx` | High |
| Review reply/report moderation | Partial; API reply has no business authorization and dashboard action is absent | `apps/api/app/api/routes/reviews.py`, `apps/dashboard/src/App.tsx` | High |
| Role-based Owner/Manager/Staff permissions | Partial model enum only; no route-level role enforcement | `apps/api/app/db/models.py`, `apps/api/app/api/deps.py` | Critical |

## Account deletion and privacy

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Soft-delete field on users | Done as a schema field | `apps/api/app/db/models.py` | Low |
| Export request UI | Partial visual only | `apps/mobile/app/privacy.tsx` | High |
| Export API/job/download | Missing | `apps/api/app/api/routes`, `apps/api/app/jobs.py` | High |
| Deletion request UI | Partial visual only | `apps/mobile/app/privacy.tsx` | High |
| Deletion API/confirmation/active-booking handling | Missing | `apps/api/app/api/routes`, `apps/api/app/db/models.py` | Critical |
| Consent and marketing preference persistence | Missing/partial local notification switch only | `apps/mobile/app/notifications.tsx`, `apps/api/app/db/models.py` | High |
| Data minimization/audit trail/retention | Partial schema audit exists, but no privacy workflow or retention job was found | `apps/api/app/db/models.py`, `apps/api/app/jobs.py` | High |

## i18n: Romanian and English

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Shared i18n package | Missing as a real translation system; package only exports language type/guard | `packages/i18n/src/index.ts` | High |
| Mobile English strings | Partial; almost all screens hard-code English | `apps/mobile/app/*.tsx` | Medium |
| Mobile Romanian strings | Partial; only a small bookings dictionary exists | `apps/mobile/src/i18n.ts` | High |
| Runtime language selection | Missing; profile displays “English” but has no action | `apps/mobile/app/profile.tsx`, `apps/mobile/src/i18n.ts` | High |
| Dashboard translations | Missing; dashboard text is hard-coded English | `apps/dashboard/src/App.tsx` | Medium |
| API error localization | Missing; errors are English server strings | `apps/api/app/api/errors.py`, route modules | Medium |

## Dark and light mode

| Item | Status | File path(s) | Risk |
|---|---|---|---|
| Semantic dark/light tokens | Done | `packages/design-tokens/src/index.ts` | Low |
| Runtime System/Dark/Light preference | Done for mobile | `apps/mobile/src/ThemeProvider.tsx`, `apps/mobile/src/theme.ts` | Low |
| Mobile screen token usage | Partial; most use theme values, but some literal colors and unshared styles remain | `apps/mobile/app/confirm.tsx`, `apps/mobile/app/components.tsx` | Medium |
| Dashboard theme | Partial; CSS variables/dark-first styling exist, but no visible user theme switch or system preference wiring | `apps/dashboard/src/App.tsx`, `apps/dashboard/src/App.css` | Medium |
| Light-mode validation across all screens | Missing evidence/tests | `apps/mobile`, `apps/dashboard` | Medium |
| Reduced-motion support | Partial; provider and booking confirmation use it, but no audit across all transitions | `apps/mobile/src/ThemeProvider.tsx`, `apps/mobile/app/confirm.tsx` | Low |
| WCAG/color-independent status | Partial; color and symbols are frequently used without text/state alternatives | mobile and dashboard source | High |

## Testing and operational evidence

| Area | Status | File path(s) | Risk |
|---|---|---|---|
| Booking E2E navigation smoke test | Done as a shallow four-step UI test | `apps/dashboard/e2e/booking-flow.spec.ts` | Medium |
| API unit/integration tests | Missing in the current tree; `pytest` previously reported no tests | `apps/api` | High |
| Availability tests | Missing | `apps/api` | Critical |
| Perks tests | Missing in current inspected source tree | `apps/api` | High |
| Waitlist tests | Missing in current inspected source tree | `apps/api` | High |
| Payment failure/refund tests | Missing | `apps/api` | Critical |
| Accessibility automated tests | Missing | `apps/mobile`, `apps/dashboard` | High |
| Load test definition | Partial; Locust scenario exists but is not a proof run and uses invalid/random booking data for contention | `loadtests/locustfile.py`, `loadtests/README.md` | High |
| CI | Partial; compile/migration/build steps exist, but no test suite, accessibility, security, or E2E gate is configured | `.github/workflows/ci.yml` | High |
| Observability | Partial; JSON logs, request IDs, readiness, optional Sentry exist; metrics/tracing/alerts are not implemented | `apps/api/app/observability.py`, `apps/api/app/main.py`, `docs/operations.md` | Medium |

## Overall conclusion

The repository has a broad product prototype and several useful backend foundations: normalized schema entities, PostgreSQL booking overlap protection for assigned staff, a configurable perk engine, transactional waitlist service, feature-flagged weekly-highlights scaffolding, semantic theme tokens, and a shallow booking E2E smoke test.

It is not yet a production-complete booking system. The highest-risk work is payment verification/refunds, real availability and hold expiry, authenticated/role-scoped admin operations, refresh-token lifecycle, account deletion/export, reliable notification delivery, and concurrency-safe point redemption. The mobile and dashboard screens currently communicate many intended features but frequently use local state or static data instead of the corresponding APIs.
