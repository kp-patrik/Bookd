import * as SecureStore from 'expo-secure-store';

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';

export class ApiError extends Error {
  status: number;
  details: unknown;

  constructor(status: number, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

export type AvailabilitySlot = {
  starts_at: string;
  ends_at: string;
  staff_id: string;
  location_id: string;
};

export type Booking = {
  id: string;
  status: string;
  starts_at: string;
  ends_at: string;
  hold_expires_at: string | null;
  party_size: number;
  business_id?: string;
  location_id?: string;
};

export type WaitlistEntry = {
  id: string;
  business_id: string;
  location_id: string;
  service_id: string;
  status: string;
  claim_expires_at: string | null;
  offered_starts_at: string | null;
  offered_ends_at: string | null;
};

export type Reward = {
  id: string;
  name: string;
  description: string | null;
  points_cost: number;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await SecureStore.getItemAsync('bookd.access_token');
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  const body: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const message = body && typeof body === 'object' && 'error' in body ? String((body as { error?: { message?: string } }).error?.message ?? 'Request failed') : 'Request failed';
    throw new ApiError(response.status, message, body);
  }
  return body as T;
}

export function getAvailability(serviceId: string, dateFrom: string, dateTo: string, locationId?: string, staffId?: string) {
  const params = new URLSearchParams({ service_id: serviceId, date_from: dateFrom, date_to: dateTo });
  if (locationId) params.set('location_id', locationId);
  if (staffId) params.set('staff_id', staffId);
  return request<{ slots: AvailabilitySlot[] }>(`/bookings/availability?${params.toString()}`);
}

export function requestBookings() {
  return request<Booking[]>('/bookings');
}

export function createHold(input: {
  business_id: string;
  location_id: string;
  service_id: string;
  staff_id?: string;
  starts_at: string;
  idempotency_key: string;
}) {
  return request<Booking>('/bookings/hold', {
    method: 'POST',
    body: JSON.stringify({ ...input, hold: true, party_size: 1 }),
  });
}

export function getBooking(bookingId: string) {
  return request<Booking>(`/bookings/${bookingId}`);
}

export function listWaitlist() {
  return request<WaitlistEntry[]>('/waitlist');
}

export function joinWaitlist(input: { business_id: string; location_id: string; service_id: string; preferred_date?: string }) {
  return request<{ id: string; status: string }>('/waitlist', { method: 'POST', body: JSON.stringify(input) });
}

export function claimWaitlist(entryId: string) {
  return request<{ status: string; booking_id: string }>(`/waitlist/${entryId}/claim`, { method: 'POST' });
}

export function declineWaitlist(entryId: string) {
  return request<{ status: string }>(`/waitlist/${entryId}/not-interested`, { method: 'POST' });
}

export function cancelBooking(bookingId: string, idempotencyKey: string, reason?: string) {
  return request<Booking>(`/bookings/${bookingId}/cancel`, { method: 'POST', body: JSON.stringify({ idempotency_key: idempotencyKey, reason }) });
}

export function getCancelPreview(bookingId: string) {
  return request<{ outcome: string; refund_minor: number; retained_minor: number; message: string }>(`/bookings/${bookingId}/cancel-preview`);
}

export function createReview(input: { booking_id: string; business_id: string; rating: number; body?: string }) {
  return request<unknown>('/reviews', { method: 'POST', body: JSON.stringify(input) });
}

export function getPerkBalance() {
  return request<{ points: number }>('/perks/balance');
}

export function listRewards() {
  return request<Reward[]>('/perks/rewards');
}

export function redeemReward(rewardId: string, idempotencyKey: string) {
  return request<{ status: string; redemption_id: string }>('/perks/redeem', {
    method: 'POST',
    body: JSON.stringify({ reward_id: rewardId, idempotency_key: idempotencyKey }),
  });
}

export function getReferralCode() {
  return request<{ code: string; link: string }>('/perks/referral');
}

export type NotificationPreference = {
  notification_type: string;
  push_enabled: boolean;
  email_enabled: boolean;
  sms_enabled: boolean;
  quiet_hours_start: string | null;
  quiet_hours_end: string | null;
};

export function listNotificationPreferences() {
  return request<NotificationPreference[]>('/notifications/preferences');
}

export function updateNotificationPreference(notificationType: string, value: Omit<NotificationPreference, 'notification_type'>) {
  return request<NotificationPreference>(`/notifications/preferences/${notificationType}`, {
    method: 'PUT',
    body: JSON.stringify({ notification_type: notificationType, ...value }),
  });
}

export function registerPushDevice(expoToken: string, platform: string) {
  return request<{ id: string; status: string }>('/notifications/devices', {
    method: 'POST',
    body: JSON.stringify({ expo_token: expoToken, platform }),
  });
}

export function startDataExport(password: string) {
  return request<{ export_id: string; status: string; download_url: string; expires_at: string }>('/me/export', {
    method: 'POST',
    body: JSON.stringify({ password }),
  });
}

export function deleteAccount(password: string) {
  return request<{ status: string; cancelled_bookings: number; anonymization_in_days: number }>('/me', {
    method: 'DELETE',
    body: JSON.stringify({ password, confirm: true }),
  });
}

export function setConsent(consentType: string, version: string, granted: boolean) {
  return request<{ consent_type: string; version: string; granted: boolean }>(`/me/consents/${consentType}`, {
    method: 'PUT',
    body: JSON.stringify({ consent_type: consentType, version, granted }),
  });
}

export function createPaymentIntent(bookingId: string, idempotencyKey: string) {
  return request<{ payment_id: string; payment_intent_id: string; client_secret: string; status: string; amount_minor: number; currency: string }>('/payments/deposit-intent', {
    method: 'POST',
    body: JSON.stringify({ booking_id: bookingId, idempotency_key: idempotencyKey }),
  });
}

export function confirmBooking(bookingId: string) {
  return request<Booking>(`/bookings/${bookingId}/confirm`, { method: 'POST' });
}

export async function saveBookingDraft(value: unknown): Promise<void> {
  await SecureStore.setItemAsync('bookd.booking_draft', JSON.stringify(value));
}

export async function readBookingDraft<T>(): Promise<T | undefined> {
  const value = await SecureStore.getItemAsync('bookd.booking_draft');
  return value ? JSON.parse(value) as T : undefined;
}

export function clearBookingDraft(): Promise<void> {
  return SecureStore.deleteItemAsync('bookd.booking_draft');
}
