# Bookd development instructions

## Working rules

- Read the relevant code and tests before changing behavior.
- Make precise, complete changes and preserve existing behavior outside the requested scope.
- Prefer existing helpers, types, tokens, validation, and error-handling patterns.
- Keep the API stateless and modular. Do not add local-disk or in-memory session state.
- Every user-facing feature must have loading, empty, error, and offline behavior where applicable.
- Do not expose a button or route for a feature that is not functional. Use an explicit feature flag while work is incomplete.
- Keep all user-facing copy in the i18n layer and support Romanian and English.
- Add or update focused tests for critical booking, payment, perk, waitlist, and authorization behavior.
- Run the smallest relevant lint, type-check, and test commands before considering a change complete.

## Security rules

- Never commit credentials, tokens, private keys, or production secrets.
- Validate all request input with Pydantic and enforce ownership and role authorization at every protected route.
- Hash passwords with a password-specific algorithm and store refresh-token state so rotation and revocation are enforceable.
- Treat PostgreSQL as the source of truth for booking conflicts. Use transactions, row locks, idempotency keys, and exclusion constraints for concurrent writes.
- Verify payment-provider signatures before processing webhooks. Never trust client-supplied payment status or amounts.
- Apply rate limits per IP, user, and business using shared infrastructure in production.
- Minimize personal data sent to external providers and support authenticated export and deletion workflows.
- Log request IDs and security-relevant failures without logging passwords, tokens, payment details, or unnecessary personal data.

## UX rules

- Use short, plain-language copy and buttons of one to three words.
- Make destructive actions explicit and recoverable where possible.
- Do not represent mock data as live data. Show an honest unavailable or empty state instead.
- Support dark and light themes, reduced motion, screen readers, large text, and color-independent status indicators.
- Preserve user input across recoverable failures and explain what happened and what to do next.
- A feature is not done until its critical path is translated, accessible, tested, and connected to its real API.
