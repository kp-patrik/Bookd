# Best of the Week

F1 is guarded by `FEATURE_WEEKLY_HIGHLIGHTS` and defaults to `false`.

The `category_taxonomy` table contains the 13 shared categories with Romanian and English labels. Businesses are assigned categories through `business_categories`. The weekly job writes precomputed business rankings to `weekly_highlights`; public discovery reads those rows through a short-lived Redis cache.

The public API is:

```text
GET /api/v1/discovery/weekly-highlights?category=barber&city=Amsterdam
```

The ranking is intentionally precomputed rather than calculated during a Home request. Scores currently combine rating quality, verified review volume, and completed bookings. The table stores a score breakdown so the dashboard can expose transparent improvement guidance. The feature remains disabled until production data, category assignments, review eligibility, and the final scoring weights are reviewed.

Apply migration `0008_weekly_highlights` before enabling the flag in an environment.
