import { useState } from 'react';
import { Alert, Linking, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../src/ThemeProvider';
import { deleteAccount, startDataExport } from '../src/api';
import { Button } from '../src/Button';

export default function PrivacyScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState<'export' | 'delete'>();
  const requestExport = async () => {
    if (!password) { Alert.alert('Recent authentication required', 'Enter your password first.'); return; }
    setBusy('export');
    try {
      const result = await startDataExport(password);
      Alert.alert('Export started', 'Your export is being prepared. The link expires in 24 hours and works once.', [{ text: 'OK' }, { text: 'Open link', onPress: () => void Linking.openURL(result.download_url) }]);
    } catch { Alert.alert('Export failed', 'Check your password and try again.'); } finally { setBusy(undefined); }
  };
  const requestDeletion = () => Alert.alert('Delete account?', 'Upcoming bookings will be cancelled and points will be lost. This action revokes your sessions immediately.', [{ text: 'Keep account', style: 'cancel' }, { text: 'Delete account', style: 'destructive', onPress: () => void performDeletion() }]);
  const performDeletion = async () => {
    if (!password) { Alert.alert('Recent authentication required', 'Enter your password first.'); return; }
    setBusy('delete');
    try { await deleteAccount(password); Alert.alert('Account disabled', 'Your sessions were revoked. Personal data will be anonymized within 30 days.', [{ text: 'Done', onPress: () => router.replace('/auth') }]); } catch { Alert.alert('Deletion failed', 'No changes were made. Try again.'); } finally { setBusy(undefined); }
  };
  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><Text style={styles.eyebrow}>Your data</Text><Text style={styles.title}>Privacy & control</Text><Text style={styles.subtitle}>Export or delete your Bookd data. Both actions require your password again.</Text><TextInput value={password} onChangeText={setPassword} secureTextEntry placeholder="Password" placeholderTextColor={theme.textMuted} style={styles.input} /><View style={styles.card}><Text style={styles.cardTitle}>Download your data</Text><Text style={styles.secondary}>Get your profile, bookings, rewards, and consent history as a portable file.</Text><Button label="Request export" onPress={() => void requestExport()} loading={busy === 'export'} secondary /></View><View style={styles.card}><Text style={styles.cardTitle}>Delete your account</Text><Text style={styles.secondary}>Upcoming bookings are cancelled and refunded according to their policy. Your account is disabled immediately; personal data is anonymized within 30 days.</Text><Button label="Delete account" onPress={requestDeletion} loading={busy === 'delete'} danger /></View><Pressable onPress={() => void Linking.openURL(process.env.EXPO_PUBLIC_PRIVACY_URL ?? 'https://bookd.app/legal/privacy')}><Text style={styles.note}>Read the full privacy policy</Text></Pressable></ScrollView></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8 }, subtitle: { color: theme.textSecondary, fontSize: 15, lineHeight: 22, marginTop: 10, marginBottom: 20 }, input: { minHeight: 50, borderWidth: 1, borderColor: theme.border, borderRadius: 12, paddingHorizontal: 14, color: theme.textPrimary, marginBottom: 12 }, card: { borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 16, marginBottom: 12 }, cardTitle: { color: theme.textPrimary, fontSize: 17, fontWeight: '700' }, secondary: { color: theme.textSecondary, fontSize: 13, lineHeight: 20, marginTop: 6 }, note: { color: theme.primary, fontSize: 13, lineHeight: 18, marginTop: 8 } }); }
