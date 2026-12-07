import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { readCachedQuery, writeCachedQuery } from './query';
import { requestBookings, type Booking } from './api';

const queryKey = ['bookings'];

async function fetchBookings(): Promise<Booking[]> { return requestBookings(); }

export function useBookings() {
  const queryClient = useQueryClient();
  const [cached, setCached] = useState<Booking[]>();
  const query = useQuery({
    queryKey,
    queryFn: fetchBookings,
    initialData: cached,
    initialDataUpdatedAt: cached ? 0 : undefined,
  });

  useEffect(() => {
    void readCachedQuery<Booking[]>(queryKey).then((value) => {
      if (value) {
        setCached(value);
        queryClient.setQueryData(queryKey, value);
      }
    });
  }, [queryClient]);

  useEffect(() => {
    if (query.data) void writeCachedQuery(queryKey, query.data);
  }, [query.data]);

  return {
    ...query,
    isOffline: query.isError && Boolean(cached),
    cachedBookings: cached,
  };
}
