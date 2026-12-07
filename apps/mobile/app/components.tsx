import { SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { ReactNode } from 'react';
import { useTheme } from '../src/ThemeProvider';

function Sample({ name, children, styles }: { name: string; children: ReactNode; styles: ReturnType<typeof createStyles> }) {
  return <View style={styles.sample}><Text style={styles.name}>{name}</Text>{children}</View>;
}

export default function ComponentsScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.eyebrow}>Bookd UI</Text>
        <Text style={styles.title}>Component gallery</Text>
        <Text style={styles.subtitle}>Dark-first primitives with comfortable tap targets and semantic surfaces.</Text>
        <Sample name="Button" styles={styles}><View style={styles.button}><Text style={styles.buttonText}>Primary action</Text></View></Sample>
        <Sample name="Input / search" styles={styles}><View style={styles.input}><Text style={styles.secondary}>Search businesses</Text></View></Sample>
        <Sample name="Chips / segmented control" styles={styles}><View style={styles.row}><View style={styles.chipSelected}><Text style={styles.buttonText}>Today</Text></View><View style={styles.chip}><Text style={styles.secondary}>Tomorrow</Text></View></View></Sample>
        <Sample name="Business card / avatar / rating / perk" styles={styles}><View style={styles.card}><View style={styles.row}><View style={styles.avatar}><Text style={styles.avatarText}>SS</Text></View><View><Text style={styles.primary}>Solstice Studio</Text><Text style={styles.secondary}>4.9 ★ · 0.8 mi</Text></View><Text style={styles.perk}>10% off</Text></View></View></Sample>
        <Sample name="Service row / price tag" styles={styles}><View style={styles.card}><View style={styles.row}><View><Text style={styles.primary}>Deep massage</Text><Text style={styles.secondary}>45 min</Text></View><Text style={styles.primary}>$89</Text></View></View></Sample>
        <Sample name="Empty / error / banner" styles={styles}><View style={styles.notice}><Text style={styles.secondary}>No bookings yet. Explore services.</Text></View><View style={styles.error}><Text style={styles.errorText}>Could not load. Try again.</Text></View></Sample>
      </ScrollView>
    </SafeAreaView>
  );
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) {
  return StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: theme.bg },
  content: { padding: 20, paddingBottom: 32 },
  eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' },
  title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8 },
  subtitle: { color: theme.textSecondary, fontSize: 15, lineHeight: 22, marginTop: 10, marginBottom: 20 },
  sample: { marginBottom: 16 },
  name: { color: theme.textMuted, fontSize: 12, fontWeight: '700', marginBottom: 8, textTransform: 'uppercase', letterSpacing: 1 },
  button: { minHeight: 48, borderRadius: 24, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' },
  buttonText: { color: theme.textPrimary, fontWeight: '700' },
  input: { minHeight: 48, borderRadius: 12, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface2, justifyContent: 'center', paddingHorizontal: 14 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  chipSelected: { minHeight: 48, borderRadius: 12, backgroundColor: theme.primarySoft, paddingHorizontal: 16, justifyContent: 'center' },
  chip: { minHeight: 48, borderRadius: 12, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface2, paddingHorizontal: 16, justifyContent: 'center' },
  card: { borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 16 },
  avatar: { width: 48, height: 48, borderRadius: 24, backgroundColor: theme.primarySoft, alignItems: 'center', justifyContent: 'center' },
  avatarText: { color: theme.primary, fontWeight: '700' },
  primary: { color: theme.textPrimary, fontWeight: '700', fontSize: 16 },
  secondary: { color: theme.textSecondary, fontSize: 14 },
  perk: { color: theme.perk, backgroundColor: theme.primarySoft, padding: 8, borderRadius: 12, marginLeft: 'auto', fontWeight: '700' },
  notice: { borderRadius: 12, backgroundColor: theme.surface2, padding: 14, marginBottom: 8 },
  error: { borderRadius: 12, borderWidth: 1, borderColor: theme.danger, padding: 14 },
  errorText: { color: theme.danger, fontWeight: '600' },
  });
}
