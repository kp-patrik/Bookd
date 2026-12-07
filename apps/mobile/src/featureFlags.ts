function enabled(value: string | undefined): boolean {
  return value === 'true';
}

export const featureFlags = {
  memberships: enabled(process.env.EXPO_PUBLIC_FEATURE_MEMBERSHIPS),
  map: enabled(process.env.EXPO_PUBLIC_FEATURE_MAP),
  supportChat: enabled(process.env.EXPO_PUBLIC_FEATURE_SUPPORT_CHAT),
  referralSharing: enabled(process.env.EXPO_PUBLIC_FEATURE_REFERRAL_SHARING),
  redeem: enabled(process.env.EXPO_PUBLIC_FEATURE_REDEEM),
  appleAuth: enabled(process.env.EXPO_PUBLIC_FEATURE_APPLE_AUTH),
  googleAuth: enabled(process.env.EXPO_PUBLIC_FEATURE_GOOGLE_AUTH),
  weeklyHighlights: enabled(process.env.EXPO_PUBLIC_FEATURE_WEEKLY_HIGHLIGHTS),
} as const;
