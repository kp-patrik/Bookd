import { useEffect, useState } from 'react';
import { Alert, Pressable, SafeAreaView, Share, StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';
import * as Clipboard from 'expo-clipboard';
import { getReferralCode } from '../src/api';
import { useTheme } from '../src/ThemeProvider';

export default function ReferralScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const [invite, setInvite] = useState<{ code: string; link: string }>();
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    void getReferralCode().then(setInvite).catch(() => Alert.alert('Could not load invite code', 'Try again.')).finally(() => setLoading(false));
  }, []);
  const copy = async () => { if (!invite) return; await Clipboard.setStringAsync(invite.code); Alert.alert('Copied', 'Your invite code is ready to paste.'); };
  const share = () => { if (invite) void Share.share({ message: `Join me on Bookd: ${invite.link}` }); };
  return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Rewards</Text><Text style={styles.title}>Bring your people.</Text><Text style={styles.subtitle}>They get the welcome offer. You earn points after their first completed and paid booking.</Text>{loading ? <Text style={styles.secondary}>Loading invite code…</Text> : <><View style={styles.code}><Text style={styles.codeLabel}>Your invite code</Text><Text style={styles.codeValue}>{invite?.code}</Text><Pressable onPress={() => void copy()} style={styles.copy}><Text style={styles.copyText}>Copy code</Text></Pressable></View><Pressable onPress={share} style={styles.primary}><Text style={styles.primaryText}>Share invite link</Text></Pressable></>}<Pressable onPress={() => router.push('/perks')} style={styles.back}><Text style={styles.secondary}>Back to perks</Text></Pressable></View></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, container: { flex: 1, padding: 20, paddingTop: 44 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8 }, subtitle: { color: theme.textSecondary, fontSize: 15, lineHeight: 22, marginTop: 10, marginBottom: 24 }, code: { borderRadius: 16, backgroundColor: theme.surface1, borderWidth: 1, borderColor: theme.border, padding: 20, alignItems: 'center', marginBottom: 14 }, codeLabel: { color: theme.textMuted, fontSize: 12, textTransform: 'uppercase', letterSpacing: 1 }, codeValue: { color: theme.textPrimary, fontSize: 24, fontWeight: '700', letterSpacing: 2, marginVertical: 10 }, copy: { minHeight: 44, justifyContent: 'center' }, copyText: { color: theme.primary, fontWeight: '700' }, primary: { minHeight: 52, borderRadius: 24, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' }, primaryText: { color: theme.textPrimary, fontWeight: '700', fontSize: 16 }, secondary: { color: theme.textSecondary, fontSize: 13, lineHeight: 20 }, back: { minHeight: 48, alignItems: 'center', justifyContent: 'center', marginTop: 'auto' } }); }
