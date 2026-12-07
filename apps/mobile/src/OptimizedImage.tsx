import { useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, View, type ImageProps } from 'react-native';
import { useTheme } from './ThemeProvider';

type Props = ImageProps & {
  label: string;
};

export function OptimizedImage({ label, style, ...props }: Props) {
  const { theme } = useTheme();
  const [loaded, setLoaded] = useState(false);

  return (
    <View accessible accessibilityLabel={label} style={[styles.container, style]}>
      <Image
        {...props}
        accessibilityIgnoresInvertColors
        resizeMode="cover"
        onLoad={() => setLoaded(true)}
        style={StyleSheet.absoluteFill}
      />
      {!loaded && <ActivityIndicator accessibilityLabel="Loading image" color={theme.primary} />}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    overflow: 'hidden',
    backgroundColor: '#1A1E28',
    alignItems: 'center',
    justifyContent: 'center',
  },
});
