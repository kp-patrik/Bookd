import { ActivityIndicator, Pressable, StyleSheet, Text } from 'react-native';
import { useTheme } from './ThemeProvider';

export function Button({ label, onPress, loading = false, disabled = false, secondary = false, danger = false }: {
  label: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  secondary?: boolean;
  danger?: boolean;
}) {
  const { theme } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: disabled || loading, busy: loading }}
      disabled={disabled || loading}
      onPress={onPress}
      style={[styles.base, { backgroundColor: secondary ? theme.surface1 : danger ? theme.danger : theme.primary, borderColor: danger ? theme.danger : theme.border, opacity: disabled ? 0.55 : 1 }]}
    >
      {loading ? <ActivityIndicator color={theme.textPrimary} /> : <Text style={[styles.text, { color: theme.textPrimary }]}>{label}</Text>}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { minHeight: 52, borderRadius: 26, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 20 },
  text: { fontSize: 16, fontWeight: '700' },
});
