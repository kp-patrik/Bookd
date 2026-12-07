import { Stack } from 'expo-router';
import { QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '../src/ThemeProvider';
import { queryClient } from '../src/query';
import { Platform } from 'react-native';
import type { PropsWithChildren } from 'react';

const PaymentProvider = Platform.OS === 'web'
  ? ({ children }: PropsWithChildren) => children
  : require('@stripe/stripe-react-native').StripeProvider;

export default function RootLayout() {
  return (
    <PaymentProvider publishableKey={process.env.EXPO_PUBLIC_STRIPE_PUBLISHABLE_KEY ?? ''}>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <Stack screenOptions={{ headerShown: false, animation: 'fade' }} />
        </ThemeProvider>
      </QueryClientProvider>
    </PaymentProvider>
  );
}
