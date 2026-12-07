import AsyncStorage from '@react-native-async-storage/async-storage';
import { QueryClient, QueryCache } from '@tanstack/react-query';

const CACHE_PREFIX = 'bookd.query.';

export const queryClient = new QueryClient({
  queryCache: new QueryCache(),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 1000 * 60 * 60 * 24,
      retry: 3,
      retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 10_000),
      refetchOnReconnect: true,
    },
  },
});

export async function readCachedQuery<T>(key: readonly unknown[]): Promise<T | undefined> {
  const value = await AsyncStorage.getItem(`${CACHE_PREFIX}${JSON.stringify(key)}`);
  return value ? (JSON.parse(value) as T) : undefined;
}

export async function writeCachedQuery<T>(key: readonly unknown[], value: T): Promise<void> {
  await AsyncStorage.setItem(`${CACHE_PREFIX}${JSON.stringify(key)}`, JSON.stringify(value));
}
