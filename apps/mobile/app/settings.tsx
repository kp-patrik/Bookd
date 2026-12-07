import { router } from 'expo-router';
import { Pressable, SafeAreaView, StyleSheet, Text, View } from 'react-native';
import { useTheme } from '../src/ThemeProvider';
import type { ThemePreference } from '../src/theme';
import { useTranslation } from '../src/i18n';

export default function SettingsScreen() {
  const { theme, preference, setPreference } = useTheme();
  const { t } = useTranslation();

  return (
    <SafeAreaView style={[styles.safeArea, { backgroundColor: theme.bg }]}>
      <View style={styles.container}>
        <Text style={[styles.eyebrow, { color: theme.primary }]} accessibilityRole="header">{t.profile.theme}</Text>
        <Text style={[styles.title, { color: theme.textPrimary }]} accessibilityRole="header">{t.settings.title}</Text>
        <Text style={[styles.subtitle, { color: theme.textSecondary }]}>{t.settings.subtitle}</Text>
        <View style={[styles.card, { backgroundColor: theme.surface1, borderColor: theme.border }]}>
          <Text style={[styles.label, { color: theme.textPrimary }]}>{t.settings.appearance}</Text>
          <View style={styles.options}>
            {(['dark', 'light', 'system'] as const).map((option: ThemePreference) => (
              <Pressable key={option} accessibilityRole="radio" accessibilityState={{ selected: preference === option }} accessibilityLabel={option === 'dark' ? t.settings.dark : option === 'light' ? t.settings.light : t.settings.system} onPress={() => setPreference(option)} style={[styles.option, { backgroundColor: preference === option ? theme.primarySoft : theme.surface2, borderColor: preference === option ? theme.primary : theme.border }]}>
                <Text style={{ color: theme.textPrimary, fontWeight: '700' }}>{option === 'dark' ? t.settings.dark : option === 'light' ? t.settings.light : t.settings.system}</Text>
                <Text style={{ color: theme.textSecondary, marginTop: 4 }}>{preference === option ? t.common.selected : t.common.choose}</Text>
              </Pressable>
            ))}
          </View>
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel={t.settings.backHome} onPress={() => router.replace('/')} style={[styles.action, { backgroundColor: theme.primary }]}><Text style={styles.actionText}>{t.settings.backHome}</Text></Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1 },
  container: { flex: 1, padding: 20, paddingTop: 32 },
  eyebrow: { fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' },
  title: { fontSize: 30, fontWeight: '700', marginTop: 8 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 10, marginBottom: 24 },
  card: { borderWidth: 1, borderRadius: 16, padding: 16 },
  label: { fontSize: 17, fontWeight: '700', marginBottom: 12 },
  options: { flexDirection: 'row', gap: 10 },
  option: { flex: 1, minHeight: 76, borderWidth: 1, borderRadius: 12, padding: 12 },
  action: { minHeight: 48, borderRadius: 24, marginTop: 'auto', alignItems: 'center', justifyContent: 'center' },
  actionText: { color: 'white', fontWeight: '700', fontSize: 16 },
});
