import { useMemo, useState } from 'react';
import { Alert, Linking, Pressable, SafeAreaView, ScrollView, Share, StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../src/ThemeProvider';
import { useTranslation } from '../src/i18n';
import { useBookings } from '../src/useBookings';
import { Button } from '../src/Button';
import { cancelBooking, getCancelPreview, type Booking } from '../src/api';

type Segment = 'Upcoming' | 'Past' | 'Waitlist';

export default function BookingsScreen() {
  const { theme } = useTheme();
  const { t } = useTranslation();
  const { data = [], isLoading, isError, refetch } = useBookings();
  const [segment, setSegment] = useState<Segment>('Upcoming');
  const [canceling, setCanceling] = useState<string>();
  const styles = createStyles(theme);
  const upcoming = useMemo(() => data.filter((item) => ['held', 'pending', 'confirmed'].includes(item.status)), [data]);
  const past = useMemo(() => data.filter((item) => !['held', 'pending', 'confirmed'].includes(item.status)), [data]);

  const cancel = async (booking: Booking) => {
    setCanceling(booking.id);
    try {
      const preview = await getCancelPreview(booking.id);
      Alert.alert('Cancel booking', `${preview.message}\nRefund: ${(preview.refund_minor / 100).toFixed(2)}\nRetained: ${(preview.retained_minor / 100).toFixed(2)}`, [
        { text: 'Keep booking', style: 'cancel' },
        { text: 'Cancel booking', style: 'destructive', onPress: () => void cancelConfirmed(booking.id) },
      ]);
    } catch { Alert.alert('Could not load cancellation policy', 'Try again.'); } finally { setCanceling(undefined); }
  };
  const cancelConfirmed = async (id: string) => {
    setCanceling(id);
    try { await cancelBooking(id, `mobile-cancel-${id}`); await refetch(); } catch { Alert.alert('Could not cancel', 'Your booking is unchanged.'); } finally { setCanceling(undefined); }
  };
  const share = (booking: Booking) => void Share.share({ message: `My Bookd appointment is ${new Date(booking.starts_at).toLocaleString()}.` });
  const calendar = (booking: Booking) => void Share.share({ message: `BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nDTSTART:${new Date(booking.starts_at).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')}\nSUMMARY:Bookd appointment\nEND:VEVENT\nEND:VCALENDAR` });

  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><Text style={styles.eyebrow}>Your calendar</Text><Text style={styles.title} accessibilityRole="header">{t.bookings}</Text><View style={styles.tabs}>{(['Upcoming', 'Past', 'Waitlist'] as Segment[]).map((item) => <Pressable key={item} onPress={() => setSegment(item)} style={[styles.tab, segment === item && styles.selected]}><Text style={styles.tabText}>{item === 'Upcoming' ? t.upcoming : item === 'Past' ? t.past : 'Waitlist'}</Text></Pressable>)}</View>{isError && <View style={styles.error}><Text style={styles.errorText}>Could not load bookings.</Text><Button label={t.refresh} onPress={() => void refetch()} secondary /></View>}{isLoading && <Text style={styles.secondary}>Loading bookings…</Text>}{!isLoading && !isError && segment !== 'Waitlist' && (segment === 'Upcoming' ? upcoming : past).map((booking) => <BookingCard key={booking.id} booking={booking} past={segment === 'Past'} canceling={canceling === booking.id} onCancel={() => void cancel(booking)} onShare={() => share(booking)} onCalendar={() => calendar(booking)} onDirections={() => void Linking.openURL('https://maps.google.com/?q=Bookd')} onReview={() => router.push({ pathname: '/review', params: { bookingId: booking.id, businessId: booking.business_id ?? '' } })} styles={styles} />)}{!isLoading && !isError && segment !== 'Waitlist' && (segment === 'Upcoming' ? upcoming : past).length === 0 && <Text style={styles.secondary}>No bookings here yet.</Text>}{segment === 'Waitlist' && <Button label="Open waitlist" onPress={() => router.push('/waitlist')} />}</ScrollView></SafeAreaView>;
}

function BookingCard({ booking, past, canceling, onCancel, onShare, onCalendar, onDirections, onReview, styles }: { booking: Booking; past: boolean; canceling: boolean; onCancel: () => void; onShare: () => void; onCalendar: () => void; onDirections: () => void; onReview: () => void; styles: ReturnType<typeof createStyles> }) {
  return <View style={styles.card}><Text style={styles.business}>Bookd appointment</Text><Text style={styles.service}>{new Date(booking.starts_at).toLocaleString()}</Text><Text style={styles.when}>{booking.status}</Text><View style={styles.actions}>{!past && <><Pressable onPress={onDirections} style={styles.action}><Text style={styles.actionText}>Directions</Text></Pressable><Pressable onPress={onCalendar} style={styles.action}><Text style={styles.actionText}>Calendar</Text></Pressable><Pressable onPress={onShare} style={styles.action}><Text style={styles.actionText}>Share</Text></Pressable><Pressable onPress={onCancel} style={styles.cancel}><Text style={styles.cancelText}>{canceling ? 'Loading…' : 'Cancel'}</Text></Pressable></>}{past && booking.status === 'completed' && <Button label="Leave review" onPress={onReview} />}</View></View>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32, paddingBottom: 32 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8, marginBottom: 20 }, tabs: { flexDirection: 'row', gap: 8, marginBottom: 16 }, tab: { flex: 1, minHeight: 48, borderRadius: 12, backgroundColor: theme.surface2, alignItems: 'center', justifyContent: 'center' }, selected: { backgroundColor: theme.primarySoft, borderWidth: 1, borderColor: theme.primary }, tabText: { color: theme.textPrimary, fontWeight: '700' }, card: { borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 16, marginBottom: 12 }, business: { color: theme.textPrimary, fontSize: 18, fontWeight: '700' }, service: { color: theme.textSecondary, marginTop: 6 }, when: { color: theme.perk, fontWeight: '700', marginTop: 12 }, secondary: { color: theme.textSecondary, marginVertical: 12 }, actions: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 16 }, action: { minHeight: 44, borderRadius: 12, borderWidth: 1, borderColor: theme.border, paddingHorizontal: 12, justifyContent: 'center' }, actionText: { color: theme.textPrimary, fontWeight: '600', fontSize: 12 }, cancel: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }, cancelText: { color: theme.danger, fontWeight: '700' }, error: { gap: 8, marginBottom: 16 }, errorText: { color: theme.danger, fontWeight: '700' } }); }
