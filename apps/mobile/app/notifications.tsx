import { useEffect, useState } from 'react';
import { Alert, Platform, SafeAreaView, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import * as Notifications from 'expo-notifications';
import { useTheme } from '../src/ThemeProvider';
import { listNotificationPreferences, registerPushDevice, updateNotificationPreference, type NotificationPreference } from '../src/api';

const types = [
  ['booking_reminder', 'Booking reminders', '24 hours and 2 hours before'],
  ['waitlist_claim', 'Waitlist openings', 'A slot is ready to claim'],
  ['perk_expiry_warning', 'Perks and rewards', 'Points, offers, and tier progress'],
  ['marketing', 'Product updates', 'New features and improvements'],
] as const;

export default function NotificationsScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const [preferences, setPreferences] = useState<Record<string, NotificationPreference>>({});
  const [quietStart, setQuietStart] = useState('22:00:00');
  const [quietEnd, setQuietEnd] = useState('08:00:00');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void Promise.all([
      listNotificationPreferences().then((items) => {
        setPreferences(Object.fromEntries(items.map((item) => [item.notification_type, item])));
        const first = items.find((item) => item.quiet_hours_start && item.quiet_hours_end);
        if (first?.quiet_hours_start) setQuietStart(first.quiet_hours_start);
        if (first?.quiet_hours_end) setQuietEnd(first.quiet_hours_end);
      }),
      registerForPush(),
    ]).catch(() => Alert.alert('Could not load notification settings', 'Try again.')).finally(() => setLoading(false));
  }, []);

  const toggle = async (type: string) => {
    const current = preferences[type] ?? { notification_type: type, push_enabled: true, email_enabled: true, sms_enabled: false, quiet_hours_start: quietStart, quiet_hours_end: quietEnd };
    const next = { ...current, push_enabled: !current.push_enabled, quiet_hours_start: quietStart, quiet_hours_end: quietEnd };
    setPreferences((items) => ({ ...items, [type]: next }));
    try { await updateNotificationPreference(type, next); } catch { setPreferences((items) => ({ ...items, [type]: current })); Alert.alert('Could not save preference', 'Your previous setting was restored.'); }
  };

  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><Text style={styles.eyebrow}>Preferences</Text><Text style={styles.title}>Stay in the loop.</Text><Text style={styles.subtitle}>These settings are saved to your Bookd account.</Text><View style={styles.card}>{types.map(([type, title, detail]) => <View key={type} style={styles.row}><View style={styles.copy}><Text style={styles.rowTitle}>{title}</Text><Text style={styles.secondary}>{detail}</Text></View><Switch disabled={loading} value={preferences[type]?.push_enabled ?? true} onValueChange={() => void toggle(type)} trackColor={{ false: theme.surface3, true: theme.primary }} thumbColor={theme.textPrimary} /></View>)}</View><Text style={styles.note}>Quiet hours are 22:00–08:00. Urgent booking and waitlist messages remain available for the next delivery window.</Text></ScrollView></SafeAreaView>;
}

async function registerForPush() {
  try {
    const permission = await Notifications.getPermissionsAsync();
    const granted = permission.status === 'granted' ? permission : await Notifications.requestPermissionsAsync();
    if (granted.status !== 'granted') return;
    const token = (await Notifications.getExpoPushTokenAsync()).data;
    await registerPushDevice(token, Platform.OS);
  } catch (error) {
    console.warn('Push registration unavailable', error);
  }
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8 }, subtitle: { color: theme.textSecondary, fontSize: 15, lineHeight: 22, marginTop: 10, marginBottom: 20 }, card: { borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, paddingHorizontal: 16 }, row: { minHeight: 76, flexDirection: 'row', alignItems: 'center', borderBottomWidth: 1, borderBottomColor: theme.border }, copy: { flex: 1, paddingRight: 12 }, rowTitle: { color: theme.textPrimary, fontWeight: '700' }, secondary: { color: theme.textSecondary, fontSize: 13, lineHeight: 19, marginTop: 4 }, note: { color: theme.textMuted, fontSize: 12, lineHeight: 18, marginTop: 16 } }); }
