# Feature flags

All incomplete features below default to **off**. A flag may only be enabled after the feature has a real API or provider integration, authorization, error handling, accessibility coverage, and focused tests.

| Feature | Flag | Default | Current behavior |
|---|---|---:|---|
| Membership screens and actions | `EXPO_PUBLIC_FEATURE_MEMBERSHIPS` | `false` | Hidden from mobile navigation and entry points |
| Static map screen | `EXPO_PUBLIC_FEATURE_MAP` | `false` | Map entry point is hidden |
| Support chat | `EXPO_PUBLIC_FEATURE_SUPPORT_CHAT` | `false` | Support-chat entry point is hidden |
| Referral copy/share | `EXPO_PUBLIC_FEATURE_REFERRAL_SHARING` | `false` | Referral sharing controls are hidden |
| Reward redemption | `EXPO_PUBLIC_FEATURE_REDEEM` | `false` | Redeem controls are hidden |
| Apple sign-in | `EXPO_PUBLIC_FEATURE_APPLE_AUTH` | `false` | Button hidden; API returns 501 |
| Google sign-in | `EXPO_PUBLIC_FEATURE_GOOGLE_AUTH` | `false` | Button hidden; API returns 501 |
| Dashboard static views | `VITE_FEATURE_DASHBOARD_STATIC_VIEWS` | `false` | Static dashboard navigation is hidden |

These are client flags for visibility only. The API remains responsible for authorization and must not treat a client flag as a security control.
