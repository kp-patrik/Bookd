import { useState } from 'react';
import { Alert, SafeAreaView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useLocalSearchParams, router } from 'expo-router';
import { useTheme } from '../src/ThemeProvider';
import { Button } from '../src/Button';
import { createReview } from '../src/api';

export default function ReviewScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const { bookingId, businessId } = useLocalSearchParams<{ bookingId?: string; businessId?: string }>();
  const [rating, setRating] = useState(5);
  const [body, setBody] = useState('');
  const [loading, setLoading] = useState(false);
  const submit = async () => {
    if (!bookingId || !businessId) { Alert.alert('Review unavailable', 'This booking is missing business details.'); return; }
    setLoading(true);
    try { await createReview({ booking_id: bookingId, business_id: businessId, rating, body }); router.replace('/bookings'); } catch { Alert.alert('Could not submit review', 'Try again.'); } finally { setLoading(false); }
  };
  return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Your visit</Text><Text style={styles.title}>Leave a review</Text><Text style={styles.label}>Rating</Text><View style={styles.stars}>{[1, 2, 3, 4, 5].map((value) => <Text key={value} onPress={() => setRating(value)} style={[styles.star, value <= rating && styles.active]}>★</Text>)}</View><Text style={styles.label}>Tell us more</Text><TextInput value={body} onChangeText={setBody} multiline placeholder="What did you love?" placeholderTextColor={theme.textMuted} style={styles.input} /><Button label="Submit review" onPress={() => void submit()} loading={loading} /><Button label="Not now" onPress={() => router.back()} secondary /></View></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, container: { flex: 1, padding: 20, gap: 16 }, eyebrow: { color: theme.primary, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700' }, label: { color: theme.textPrimary, fontWeight: '700' }, stars: { flexDirection: 'row', gap: 10 }, star: { color: theme.textMuted, fontSize: 38 }, active: { color: theme.warning }, input: { minHeight: 120, borderWidth: 1, borderColor: theme.border, borderRadius: 14, padding: 14, color: theme.textPrimary, textAlignVertical: 'top' } }); }
