import { useEffect, useState } from 'react';
import { Alert, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';
import { Button } from '../src/Button';
import { getPerkBalance, listRewards, redeemReward, type Reward } from '../src/api';
import { useTheme } from '../src/ThemeProvider';

export default function PerksScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const [points, setPoints] = useState<number>();
  const [rewards, setRewards] = useState<Reward[]>([]);
  const [loading, setLoading] = useState(true);
  const [redeeming, setRedeeming] = useState<string>();

  const load = async () => {
    setLoading(true);
    try {
      const [balance, availableRewards] = await Promise.all([getPerkBalance(), listRewards()]);
      setPoints(balance.points);
      setRewards(availableRewards);
    } catch {
      Alert.alert('Could not load perks', 'Check your connection and try again.');
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { void load(); }, []);

  const redeem = async (reward: Reward) => {
    setRedeeming(reward.id);
    try {
      await redeemReward(reward.id, `mobile-redeem-${reward.id}-${Date.now()}`);
      Alert.alert('Reward redeemed', 'Your reward is ready to use.');
      await load();
    } catch {
      Alert.alert('Could not redeem reward', 'Your points were not changed.');
    } finally {
      setRedeeming(undefined);
    }
  };

  return <SafeAreaView style={styles.safeArea}><ScrollView contentContainerStyle={styles.content}><Text style={styles.eyebrow}>Rewards</Text><Text style={styles.title}>Your perks</Text>{loading ? <Text style={styles.secondary}>Loading perks…</Text> : <><View style={styles.balance}><Text style={styles.balanceLabel}>Available points</Text><Text style={styles.points}>{points ?? 0}</Text></View><Text style={styles.sectionTitle}>Spend your points</Text>{rewards.length === 0 && <Text style={styles.secondary}>No rewards are available right now.</Text>}{rewards.map((reward) => <View key={reward.id} style={styles.reward}><View style={styles.rewardCopy}><Text style={styles.rewardTitle}>{reward.name}</Text><Text style={styles.secondary}>{reward.description ?? `${reward.points_cost} points`}</Text></View><Button label="Redeem" onPress={() => void redeem(reward)} loading={redeeming === reward.id} disabled={(points ?? 0) < reward.points_cost} /></View>)}<Button label="Invite a friend" onPress={() => router.push('/referral')} secondary /><Button label="Refresh" onPress={() => void load()} secondary /></>}</ScrollView></SafeAreaView>;
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) { return StyleSheet.create({ safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 32, paddingBottom: 32, gap: 12 }, eyebrow: { color: theme.primary, fontSize: 12, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' }, title: { color: theme.textPrimary, fontSize: 30, fontWeight: '700', marginBottom: 8 }, balance: { borderRadius: 24, backgroundColor: theme.primarySoft, padding: 20 }, balanceLabel: { color: theme.textSecondary }, points: { color: theme.textPrimary, fontSize: 42, fontWeight: '700', marginTop: 6 }, sectionTitle: { color: theme.textPrimary, fontSize: 18, fontWeight: '700', marginTop: 14 }, reward: { minHeight: 82, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderRadius: 16, backgroundColor: theme.surface1, borderWidth: 1, borderColor: theme.border, padding: 14 }, rewardCopy: { flex: 1, paddingRight: 10 }, rewardTitle: { color: theme.textPrimary, fontWeight: '700' }, secondary: { color: theme.textSecondary, fontSize: 13, lineHeight: 20 } }); }
