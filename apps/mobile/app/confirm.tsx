import { useEffect, useState } from 'react';
import { Alert, Linking, Platform, Pressable, SafeAreaView, Share, StyleSheet, Text, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import { useTheme } from '../src/ThemeProvider';
import { clearBookingDraft, createPaymentIntent, getBooking, type Booking } from '../src/api';
import { Button } from '../src/Button';

const usePaymentSheet = Platform.OS === 'web'
  ? () => ({ initPaymentSheet: async () => ({ error: undefined }), presentPaymentSheet: async () => ({ error: undefined }) })
  : require('@stripe/stripe-react-native').useStripe;

export default function ConfirmScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const { bookingId, startsAt } = useLocalSearchParams<{ bookingId?: string; startsAt?: string }>();
  const { initPaymentSheet, presentPaymentSheet } = usePaymentSheet();
  const [booking, setBooking] = useState<Booking>();
  const [loading, setLoading] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();

  const pollBooking = async () => {
    if (!bookingId) return undefined;
    for (let attempt = 0; attempt < 15; attempt += 1) {
      const current = await getBooking(bookingId);
      setBooking(current);
      if (current.status === 'confirmed' || current.status === 'cancelled' || current.status === 'expired') return current;
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
    return undefined;
  };

  const pay = async () => {
    if (!bookingId || loading) return;
    setLoading(true);
    setError(undefined);
    try {
      const intent = await createPaymentIntent(bookingId, `mobile-payment-${bookingId}`);
      const initialized = await initPaymentSheet({
        merchantDisplayName: 'Bookd',
        paymentIntentClientSecret: intent.client_secret,
        allowsDelayedPaymentMethods: false,
      });
      if (initialized.error) throw new Error(initialized.error.message);
      const presented = await presentPaymentSheet();
      if (presented.error) throw new Error(presented.error.message);
      setPending(true);
      const result = await pollBooking();
      if (result?.status === 'confirmed') {
        await clearBookingDraft();
        return;
      }
      setError('Payment is still processing. We will keep checking your booking.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Payment failed. Try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void getBooking(bookingId ?? '').then(setBooking).catch(() => undefined); }, [bookingId]);

  const appointment = startsAt ? new Date(startsAt) : new Date();
  const share = () => void Share.share({ message: `My Bookd appointment is ${appointment.toLocaleString()}.` });
  const directions = () => void Linking.openURL('https://maps.google.com/?q=Bookd');
  const calendar = () => void Share.share({ message: `BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nDTSTART:${appointment.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')}\nSUMMARY:Bookd appointment\nEND:VEVENT\nEND:VCALENDAR` });

  if (booking?.status === 'confirmed') {
    return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Confirmed</Text><Text style={styles.title}>You’re booked.</Text><Text style={styles.secondary}>{appointment.toLocaleString()}</Text><View style={styles.actions}><Button label="Add to calendar" onPress={calendar} /><Button label="Get directions" onPress={directions} secondary /><Button label="Share" onPress={share} secondary /></View><Button label="Done" onPress={() => router.replace('/')} /></View></SafeAreaView>;
  }

  return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Payment</Text><Text style={styles.title}>Secure your appointment</Text><View style={styles.card}><Text style={styles.rowTitle}>{appointment.toLocaleString()}</Text><Text style={styles.secondary}>Your booking is held while payment is completed.</Text>{pending && <Text style={styles.pending}>Waiting for payment confirmation…</Text>}{error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}</View><View style={styles.footer}><Button label="Try again" onPress={() => void pay()} loading={loading} disabled={!bookingId} /><Pressable onPress={() => Alert.alert('Hold cancelled', 'You can pick another time.', [{ text: 'Pick again', onPress: () => router.back() }])}><Text style={styles.cancel}>Cancel</Text></Pressable></View></View></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) {
  return StyleSheet.create({
    safeArea: { flex: 1, backgroundColor: theme.bg }, container: { flex: 1, padding: 20, paddingTop: 32 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8, marginBottom: 20 }, card: { backgroundColor: theme.surface1, borderRadius: 20, borderWidth: 1, borderColor: theme.border, padding: 20 }, rowTitle: { color: theme.textPrimary, fontSize: 18, fontWeight: '700' }, secondary: { color: theme.textSecondary, marginTop: 8, lineHeight: 21 }, pending: { color: theme.warning, fontWeight: '700', marginTop: 16 }, error: { color: theme.danger, marginTop: 16 }, actions: { gap: 12, marginVertical: 28 }, footer: { marginTop: 'auto', gap: 16 }, cancel: { color: theme.textSecondary, textAlign: 'center', padding: 12 },
  });
}
