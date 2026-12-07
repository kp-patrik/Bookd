import { useEffect, useState } from 'react';
import { Alert, SafeAreaView, StyleSheet, Text, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import { useTheme } from '../src/ThemeProvider';
import { Button } from '../src/Button';
import { claimWaitlist, declineWaitlist, joinWaitlist, listWaitlist, type WaitlistEntry } from '../src/api';

export default function WaitlistScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const params = useLocalSearchParams<{ entryId?: string; businessId?: string; locationId?: string; serviceId?: string }>();
  const [entries, setEntries] = useState<WaitlistEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const offered = entries.find((entry) => entry.id === params.entryId) ?? entries.find((entry) => entry.status === 'offered');

  const load = async () => { try { setEntries(await listWaitlist()); } catch { Alert.alert('Could not load waitlist', 'Try again.'); } };
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    if (!offered?.claim_expires_at) return undefined;
    const timer = setInterval(() => setSeconds(Math.max(0, Math.floor((new Date(offered.claim_expires_at ?? '').getTime() - Date.now()) / 1000))), 1000);
    return () => clearInterval(timer);
  }, [offered?.claim_expires_at]);

  const join = async () => {
    if (!params.businessId || !params.locationId || !params.serviceId) { Alert.alert('Choose a business first', 'Open waitlist from a business service.'); return; }
    setLoading(true);
    try { await joinWaitlist({ business_id: params.businessId, location_id: params.locationId, service_id: params.serviceId }); await load(); } catch { Alert.alert('Could not join waitlist', 'Check your connection and try again.'); } finally { setLoading(false); }
  };
  const claim = async () => {
    if (!offered) return;
    setLoading(true);
    try { const result = await claimWaitlist(offered.id); router.replace({ pathname: '/confirm', params: { bookingId: result.booking_id, startsAt: offered.offered_starts_at ?? '' } }); } catch { Alert.alert('Just taken', 'This slot was claimed by someone else.'); await load(); } finally { setLoading(false); }
  };
  const decline = async () => { if (!offered) return; setLoading(true); try { await declineWaitlist(offered.id); await load(); } catch { Alert.alert('Could not decline offer', 'Try again.'); } finally { setLoading(false); } };
  const time = `${Math.floor(seconds / 60).toString().padStart(2, '0')}:${(seconds % 60).toString().padStart(2, '0')}`;

  return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Flexible booking</Text><Text style={styles.title}>{offered ? 'A slot opened' : 'Join a waitlist'}</Text>{offered ? <View style={styles.card}><Text style={styles.rowTitle}>Claim this appointment</Text><Text style={styles.secondary}>{offered.offered_starts_at ? new Date(offered.offered_starts_at).toLocaleString() : 'New slot available'}</Text><Text style={styles.countdown}>Expires in {time}</Text><Button label="Claim slot" onPress={() => void claim()} loading={loading} /><View style={styles.gap} /><Button label="Not interested" onPress={() => void decline()} disabled={loading} secondary /></View> : <><Text style={styles.secondary}>We’ll notify you when a slot opens and give you 10 minutes to claim it.</Text><Button label="Join waitlist" onPress={() => void join()} loading={loading} /><View style={styles.gap} /><Button label="Refresh" onPress={() => void load()} secondary /></>}<Button label="View my bookings" onPress={() => router.push('/bookings')} secondary /></View></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, container: { flex: 1, padding: 20, paddingTop: 40, gap: 16 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700' }, card: { backgroundColor: theme.surface1, borderRadius: 18, borderWidth: 1, borderColor: theme.border, padding: 18 }, rowTitle: { color: theme.textPrimary, fontSize: 18, fontWeight: '700' }, secondary: { color: theme.textSecondary, lineHeight: 21 }, countdown: { color: theme.warning, fontWeight: '700', marginVertical: 18 }, gap: { height: 8 } }); }
