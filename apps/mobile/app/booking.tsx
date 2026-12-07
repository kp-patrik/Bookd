import { useEffect, useMemo, useState } from 'react';
import { Alert, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import * as Haptics from 'expo-haptics';
import { useTheme } from '../src/ThemeProvider';
import { ApiError, AvailabilitySlot, createHold, getAvailability, readBookingDraft, saveBookingDraft } from '../src/api';
import { Button } from '../src/Button';

type Draft = { businessId: string; locationId: string; serviceId: string; staffId?: string; step: number; startsAt?: string };

export default function BookingScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const params = useLocalSearchParams<{ businessId?: string; locationId?: string; serviceId?: string; serviceName?: string; servicePrice?: string }>();
  const [draft, setDraft] = useState<Draft>({
    businessId: params.businessId ?? '',
    locationId: params.locationId ?? '',
    serviceId: params.serviceId ?? '',
    step: 1,
  });
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [slotsError, setSlotsError] = useState(false);
  const [holding, setHolding] = useState(false);
  const [holdExpiresAt, setHoldExpiresAt] = useState<string>();
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    void readBookingDraft<Draft>().then((saved) => {
      if (saved && saved.businessId === draft.businessId && saved.serviceId === draft.serviceId) setDraft(saved);
    });
  }, []);

  useEffect(() => { void saveBookingDraft(draft); }, [draft]);

  const loadSlots = async () => {
    if (!draft.serviceId) {
      setSlotsError(true);
      return;
    }
    setLoadingSlots(true);
    setSlotsError(false);
    try {
      const start = new Date();
      const end = new Date(start);
      end.setDate(start.getDate() + 14);
      const response = await getAvailability(draft.serviceId, start.toISOString().slice(0, 10), end.toISOString().slice(0, 10), draft.locationId, draft.staffId);
      setSlots(response.slots);
    } catch {
      setSlotsError(true);
    } finally {
      setLoadingSlots(false);
    }
  };

  useEffect(() => { if (draft.step === 3) void loadSlots(); }, [draft.step, draft.staffId]);

  useEffect(() => {
    if (!holdExpiresAt) return undefined;
    const update = () => setSeconds(Math.max(0, Math.floor((new Date(holdExpiresAt).getTime() - Date.now()) / 1000)));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [holdExpiresAt]);

  useEffect(() => {
    if (holdExpiresAt && seconds === 0) {
      setHoldExpiresAt(undefined);
      Alert.alert('Hold expired', 'This slot was released. Pick another time.', [{ text: 'Pick again', onPress: () => setDraft((value) => ({ ...value, step: 3, startsAt: undefined })) }]);
    }
  }, [seconds, holdExpiresAt]);

  const selectedSlot = useMemo(() => slots.find((slot) => slot.starts_at === draft.startsAt), [slots, draft.startsAt]);
  const next = () => setDraft((value) => ({ ...value, step: Math.min(4, value.step + 1) }));
  const reserve = async () => {
    if (!selectedSlot) return;
    setHolding(true);
    try {
      const booking = await createHold({
        business_id: draft.businessId,
        location_id: selectedSlot.location_id,
        service_id: draft.serviceId,
        staff_id: selectedSlot.staff_id,
        starts_at: selectedSlot.starts_at,
        idempotency_key: `mobile-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      });
      setHoldExpiresAt(booking.hold_expires_at ?? undefined);
      router.push({ pathname: '/confirm', params: { bookingId: booking.id, startsAt: booking.starts_at } });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        Alert.alert('Slot taken', 'That time was just booked. Pick an alternative.', [{ text: 'Pick again', onPress: () => { setDraft((value) => ({ ...value, step: 3, startsAt: undefined })); void loadSlots(); } }]);
      } else if (error instanceof ApiError && error.status === 401) {
        await saveBookingDraft(draft);
        router.push('/auth');
      } else {
        Alert.alert('Could not reserve', 'Check your connection and try again.');
      }
    } finally {
      setHolding(false);
    }
  };

  const dateLabel = draft.startsAt ? new Date(draft.startsAt).toLocaleString() : 'Choose a time';
  const minutes = Math.floor(seconds / 60).toString().padStart(2, '0');
  const remaining = (seconds % 60).toString().padStart(2, '0');
  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.progress}><Text style={styles.eyebrow}>Step {draft.step} of 4</Text>{holdExpiresAt && <Text style={styles.hold}>Held {minutes}:{remaining}</Text>}</View>
        <Text style={styles.title}>{draft.step === 1 ? 'Choose services' : draft.step === 2 ? 'Choose your specialist' : draft.step === 3 ? 'Pick a time' : 'Review and pay'}</Text>
        {draft.step === 1 && <View style={styles.card}><Text style={styles.rowTitle}>{params.serviceName ?? 'Selected service'}</Text><Text style={styles.secondary}>{params.servicePrice ? `${params.servicePrice} · final price` : 'Price calculated by the business'}</Text></View>}
        {draft.step === 2 && <View style={styles.list}><Select label="Any available" selected={!draft.staffId} onPress={() => setDraft((value) => ({ ...value, staffId: undefined }))} styles={styles} /><Text style={styles.secondary}>The server chooses the least busy eligible specialist.</Text></View>}
        {draft.step === 3 && <><Text style={styles.secondary}>{loadingSlots ? 'Loading available times…' : slotsError ? 'Could not load availability.' : slots.length === 0 ? 'No times are available in the next 14 days.' : 'Choose an available time.'}</Text>{slotsError && <Button label="Try again" onPress={() => void loadSlots()} secondary />}{slots.length > 0 && <View style={styles.slotGrid}>{slots.map((slot) => <Pressable key={`${slot.starts_at}-${slot.staff_id}`} onPress={() => setDraft((value) => ({ ...value, startsAt: slot.starts_at }))} style={[styles.slot, draft.startsAt === slot.starts_at && styles.selected]}><Text style={styles.slotText}>{new Date(slot.starts_at).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' })}</Text></Pressable>)}</View>}</>}
        {draft.step === 4 && <View style={styles.card}><Text style={styles.rowTitle}>{params.serviceName ?? 'Service'}</Text><Text style={styles.secondary}>{dateLabel}</Text><Text style={styles.secondary}>One guest · secure payment in the next step</Text></View>}
        <View style={styles.footer}>{draft.step > 1 && <Button label="Back" onPress={() => setDraft((value) => ({ ...value, step: value.step - 1 }))} secondary />}{draft.step < 4 ? <Button label="Continue" onPress={next} disabled={draft.step === 3 && !draft.startsAt} /> : <Button label="Reserve slot" onPress={() => void reserve()} loading={holding} disabled={!selectedSlot} />}</View>
      </ScrollView>
    </SafeAreaView>
  );
}

function Select({ label, selected, onPress, styles }: { label: string; selected: boolean; onPress: () => void; styles: ReturnType<typeof createStyles> }) {
  return <Pressable onPress={onPress} style={[styles.card, selected && styles.selected]}><Text style={styles.rowTitle}>{selected ? '✓ ' : ''}{label}</Text></Pressable>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) {
  return StyleSheet.create({
    safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 24, paddingBottom: 36 }, progress: { flexDirection: 'row', justifyContent: 'space-between' }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, hold: { color: theme.warning, fontWeight: '700', fontVariant: ['tabular-nums'] }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8, marginBottom: 20 }, card: { backgroundColor: theme.surface1, borderRadius: 16, borderWidth: 1, borderColor: theme.border, padding: 16, marginBottom: 12 }, selected: { borderColor: theme.primary, backgroundColor: theme.primarySoft }, rowTitle: { color: theme.textPrimary, fontSize: 16, fontWeight: '700' }, secondary: { color: theme.textSecondary, lineHeight: 21, marginBottom: 12 }, list: { gap: 12 }, slotGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 16 }, slot: { minHeight: 52, borderRadius: 12, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface2, paddingHorizontal: 12, justifyContent: 'center' }, slotText: { color: theme.textPrimary, fontWeight: '600' }, footer: { flexDirection: 'row', gap: 10, marginTop: 28 },
  });
}
