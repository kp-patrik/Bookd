function enabled(value: string | undefined): boolean {
  return value === 'true';
}

export const featureFlags = {
  staticViews: enabled(import.meta.env.VITE_FEATURE_DASHBOARD_STATIC_VIEWS),
} as const;
