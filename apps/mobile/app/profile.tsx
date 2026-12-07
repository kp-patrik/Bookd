import { router } from 'expo-router';
import { Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useTheme } from '../src/ThemeProvider';
import { featureFlags } from '../src/featureFlags';
import { useTranslation } from '../src/i18n';

const items = [
  ['Personal information', 'Sam Patel', null],
  ['Payment methods', '2 cards saved', null],
  ['Favorites', '4 businesses', null],
  ['Notifications', 'Bookings, perks', '/notifications'],
  ['Privacy & data', 'Export or delete your data', '/privacy'],
  ...(featureFlags.supportChat ? [['Help & support', 'Chat with us', '/support'] as const] : []),
] as const;

export default function ProfileScreen() {
  const { theme } = useTheme();
  const { t, language, changeLanguage } = useTranslation();
  const styles = createStyles(theme);
  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><View style={styles.profileHeader}><View style={styles.avatar}><Text style={styles.avatarText}>S</Text></View><View><Text style={styles.name}>Sam Patel</Text><Text style={styles.secondary}>sam@example.com</Text></View></View><Text style={styles.sectionTitle}>{t.profile.account}</Text>{items.map(([label, detail, path]) => <Pressable key={label} accessibilityRole="button" accessibilityLabel={label} onPress={() => path && router.push(path)} style={styles.item}><View><Text style={styles.itemLabel}>{label}</Text><Text style={styles.secondary}>{detail}</Text></View><Text style={styles.arrow}>›</Text></Pressable>)}<Text style={styles.sectionTitle}>{t.profile.preferences}</Text><Pressable accessibilityRole="button" accessibilityLabel={t.profile.theme} onPress={() => router.push('/settings')} style={styles.item}><View><Text style={styles.itemLabel}>{t.profile.theme}</Text><Text style={styles.secondary}>{t.profile.themeValue}</Text></View><Text style={styles.arrow}>›</Text></Pressable><Pressable accessibilityRole="button" accessibilityLabel={t.profile.language} onPress={() => void changeLanguage(language === 'en' ? 'ro' : 'en')} style={styles.item}><View><Text style={styles.itemLabel}>{t.profile.language}</Text><Text style={styles.secondary}>{t.profile.languageValue}</Text></View><Text style={styles.arrow}>›</Text></Pressable><Pressable accessibilityRole="link" accessibilityLabel={t.profile.legal} onPress={() => router.push('/legal')}><Text style={styles.legal}>{t.profile.legal}</Text></Pressable></ScrollView></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32, paddingBottom: 32 }, profileHeader: { flexDirection: 'row', alignItems: 'center', marginBottom: 24 }, avatar: { width: 64, height: 64, borderRadius: 32, backgroundColor: theme.primarySoft, alignItems: 'center', justifyContent: 'center', marginRight: 14 }, avatarText: { color: theme.primary, fontSize: 24, fontWeight: '700' }, name: { color: theme.textPrimary, fontSize: 22, fontWeight: '700' }, secondary: { color: theme.textSecondary, fontSize: 13, marginTop: 4 }, sectionTitle: { color: theme.textPrimary, fontSize: 18, fontWeight: '700', marginTop: 12, marginBottom: 10 }, item: { minHeight: 64, borderBottomWidth: 1, borderBottomColor: theme.border, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }, itemLabel: { color: theme.textPrimary, fontWeight: '700' }, arrow: { color: theme.primary, fontSize: 26 }, legal: { color: theme.textMuted, textAlign: 'center', fontSize: 12, marginTop: 28 } }); }
