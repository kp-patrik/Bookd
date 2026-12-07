import { Linking, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useTheme } from '../src/ThemeProvider';

export default function LegalScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const links = [
    ['Terms of service', process.env.EXPO_PUBLIC_TERMS_URL ?? 'https://bookd.app/legal/terms'],
    ['Privacy policy', process.env.EXPO_PUBLIC_PRIVACY_URL ?? 'https://bookd.app/legal/privacy'],
    ['Cookie policy', process.env.EXPO_PUBLIC_COOKIE_URL ?? 'https://bookd.app/legal/cookies'],
    ['Cancellation policy', process.env.EXPO_PUBLIC_CANCELLATION_URL ?? 'https://bookd.app/legal/cancellation'],
  ] as const;
  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><Text style={styles.eyebrow}>Bookd</Text><Text style={styles.title}>Legal</Text>{links.map(([item, url]) => <Pressable key={item} onPress={() => void Linking.openURL(url)} style={styles.item}><Text style={styles.itemText}>{item}</Text><Text style={styles.arrow}>›</Text></Pressable>)}<Text style={styles.note}>Policies are shown before confirmation whenever they affect your booking, payment, or refund.</Text></ScrollView></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8, marginBottom: 20 }, item: { minHeight: 60, borderBottomWidth: 1, borderBottomColor: theme.border, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }, itemText: { color: theme.textPrimary, fontWeight: '700' }, arrow: { color: theme.primary, fontSize: 26 }, note: { color: theme.textMuted, fontSize: 12, lineHeight: 18, marginTop: 20 } }); }
