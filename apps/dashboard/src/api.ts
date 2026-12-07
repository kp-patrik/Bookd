const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1';

export type CalendarBooking = {
  id: string;
  staff_id: string;
  customer_id: string;
  status: string;
  starts_at: string;
  ends_at: string;
  service: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem('bookd.dashboard.access_token');
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init?.headers ?? {}) },
  });
  if (!response.ok) throw new Error(response.status === 401 ? 'Authentication required' : 'Request failed');
  return response.json() as Promise<T>;
}

export function listCalendarBookings(startsAt: Date, endsAt: Date) {
  const query = new URLSearchParams({ starts_at: startsAt.toISOString(), ends_at: endsAt.toISOString() });
  return request<{ items: CalendarBooking[] }>(`/business-admin/calendar?${query}`);
}

export function updateCalendarBooking(id: string, startsAt: Date, endsAt: Date) {
  const query = new URLSearchParams({ starts_at: startsAt.toISOString(), ends_at: endsAt.toISOString() });
  return request<{ id: string; status: string }>(`/business-admin/calendar/${id}/reschedule?${query}`, { method: 'POST' });
}

export function updateBookingStatus(id: string, status: 'completed' | 'no_show' | 'cancelled') {
  return request<{ id: string; status: string }>(`/business-admin/calendar/${id}/status?status=${status}`, { method: 'POST' });
}

export function blockTime(startsAt: Date, endsAt: Date, staffId: string) {
  const query = new URLSearchParams({ starts_at: startsAt.toISOString(), ends_at: endsAt.toISOString(), staff_id: staffId });
  return request<{ id: string; status: string }>(`/business-admin/calendar/block?${query}`, { method: 'POST' });
}

export type AdminRow = Record<string, string | number | null>;

export function listAdminResource(resource: 'services' | 'staff' | 'clients' | 'reviews', query = '') {
  const suffix = `/business-admin/${resource}${query ? `?q=${encodeURIComponent(query)}` : ''}`;
  return request<AdminRow[] | { items: AdminRow[] }>(suffix).then((result) => Array.isArray(result) ? { items: result } : result);
}

export function replyToReview(id: string, reply: string) {
  return request<AdminRow>(`/reviews/${id}/reply`, { method: 'POST', body: JSON.stringify({ reply }) });
}

export function getAnalytics(startsAt?: Date, endsAt?: Date) {
  const query = new URLSearchParams();
  if (startsAt) query.set('starts_at', startsAt.toISOString());
  if (endsAt) query.set('ends_at', endsAt.toISOString());
  return request<{ revenue: number; bookings: number; occupancy: number; no_show_rate: number; top_services: { name: string; revenue: number }[] }>(`/business-admin/analytics?${query}`);
}

export type WeeklyHighlight = {
  rank: number;
  badge: string;
  business_id: string;
  business_name: string;
  rating: number;
  review_count: number;
  score_breakdown: Record<string, number>;
};

export function getWeeklyHighlights(category: string, city: string) {
  return request<{ items: WeeklyHighlight[]; week_start: string }>(
    `/discovery/weekly-highlights?category=${encodeURIComponent(category)}&city=${encodeURIComponent(city)}`,
  );
}
