import { router } from 'expo-router';
import { Pressable, SafeAreaView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useTheme } from '../src/ThemeProvider';

export default function LocationScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  return <SafeAreaView style={styles.safeArea}><View style={styles.container}><Text style={styles.eyebrow}>Your area</Text><Text style={styles.title}>Where should we look?</Text><Text style={styles.subtitle}>We use your location to show nearby availability and perks. You can change this anytime.</Text><Pressable style={styles.primary} onPress={() => router.replace('/')}><Text style={styles.primaryText}>Use my location</Text></Pressable><Text style={styles.or}>or choose manually</Text><TextInput placeholder="Search city or neighborhood" placeholderTextColor={theme.textMuted} style={styles.input} onSubmitEditing={() => router.replace('/')} /><Pressable style={styles.skip} onPress={() => router.replace('/')}><Text style={styles.secondary}>Not now</Text></Pressable></View></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, container: { flex: 1, padding: 20, paddingTop: 56 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginTop: 8 }, subtitle: { color: theme.textSecondary, fontSize: 15, lineHeight: 22, marginTop: 12, marginBottom: 24 }, primary: { minHeight: 48, borderRadius: 24, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' }, primaryText: { color: theme.textPrimary, fontWeight: '700', fontSize: 16 }, or: { color: theme.textMuted, textAlign: 'center', marginVertical: 18 }, input: { minHeight: 52, borderRadius: 12, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface2, color: theme.textPrimary, paddingHorizontal: 14 }, skip: { minHeight: 48, alignItems: 'center', justifyContent: 'center', marginTop: 'auto' }, secondary: { color: theme.textSecondary, fontWeight: '600' } }); }
