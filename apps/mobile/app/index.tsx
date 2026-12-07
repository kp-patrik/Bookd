import { useEffect, useState } from 'react';
import { router } from 'expo-router';
import * as Haptics from 'expo-haptics';
import { Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useTheme } from '../src/ThemeProvider';
import { featureFlags } from '../src/featureFlags';

const categories = ['All', 'Barber', 'Hair', 'Nails', 'Beauty', 'Spa'];
const businesses = [
  { id: 'solstice', name: 'Solstice Studio', category: 'Spa', rating: '4.9', distance: '0.8 mi', next: '2:30 PM', price: '$$' },
  { id: 'northline', name: 'Northline Beauty', category: 'Beauty', rating: '4.8', distance: '1.2 mi', next: '3:15 PM', price: '$$$' },
  { id: 'oak', name: 'Oak & Ivy', category: 'Hair', rating: '4.7', distance: '1.5 mi', next: '5:00 PM', price: '$$' },
];
type Highlight = { rank: number; badge: string; business_id: string; business_name: string; rating: number; review_count: number };

export default function HomeScreen() {
  const { theme } = useTheme();
  const styles = createStyles(theme);
  const [category, setCategory] = useState('All');
  const [query, setQuery] = useState('');
  const [showFilters, setShowFilters] = useState(false);
  const [highlights, setHighlights] = useState<Highlight[]>([]);
  useEffect(() => {
    if (!featureFlags.weeklyHighlights) return;
    void fetch('http://localhost:8000/api/v1/discovery/weekly-highlights?category=barber&city=Amsterdam')
      .then((response) => response.ok ? response.json() as Promise<{ items: Highlight[] }> : Promise.reject(new Error('highlights_unavailable')))
      .then((payload) => setHighlights(payload.items))
      .catch(() => setHighlights([]));
  }, []);
  const visible = businesses.filter((business) =>
    (category === 'All' || business.category === category)
      && business.name.toLowerCase().includes(query.toLowerCase()),
  );
  const selectCategory = (value: string) => {
    setCategory(value);
    void Haptics.selectionAsync();
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <View style={styles.header}>
          <View><Text style={styles.greeting}>Good afternoon</Text><Text style={styles.brand}>Find your next reset</Text></View>
          <View style={styles.headerActions}><Pressable onPress={() => router.push('/bookings')} style={styles.headerButton}><Text style={styles.headerButtonText}>Bookings</Text></Pressable><Pressable onPress={() => router.push('/profile')} style={styles.avatar}><Text style={styles.avatarText}>S</Text></Pressable></View>
        </View>
        <Pressable style={styles.locationChip} onPress={() => router.push('/location')}>
          <Text style={styles.locationIcon}>⌖</Text><Text style={styles.locationText}>Riverfront, Amsterdam</Text><Text style={styles.chevron}>›</Text>
        </Pressable>
        <View style={styles.searchBox}><Text style={styles.searchIcon}>⌕</Text><TextInput value={query} onChangeText={setQuery} placeholder="Search a service or business" placeholderTextColor={theme.textMuted} style={styles.searchInput} /></View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
          {categories.map((item) => <Pressable key={item} onPress={() => selectCategory(item)} style={[styles.chip, category === item && styles.chipSelected]}><Text style={[styles.chipText, category === item && styles.chipTextSelected]}>{item}</Text></Pressable>)}
          <Pressable onPress={() => setShowFilters((value) => !value)} style={[styles.chip, showFilters && styles.chipSelected]}><Text style={styles.chipText}>Filters</Text></Pressable>
        </ScrollView>
        {showFilters && <View style={styles.filterPanel}><Text style={styles.filterTitle}>Refine your search</Text><View style={styles.filterRow}><Text style={styles.filterText}>Available today</Text><Text style={styles.filterValue}>On</Text></View><View style={styles.filterRow}><Text style={styles.filterText}>Perks available</Text><Text style={styles.filterValue}>On</Text></View><View style={styles.filterRow}><Text style={styles.filterText}>Under 2 miles</Text><Text style={styles.filterValue}>On</Text></View></View>}
        {featureFlags.weeklyHighlights && highlights.length > 0 && <><View style={styles.sectionHeader}><Text style={styles.sectionTitle}>Best this week</Text><Text style={styles.muted}>Barber · Amsterdam</Text></View><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.horizontalList}>{highlights.map((highlight) => <Pressable key={highlight.business_id} accessibilityRole="button" onPress={() => router.push({ pathname: '/business', params: { id: highlight.business_id } })} style={styles.highlightCard}><View style={styles.highlightImage}><Text style={styles.highlightRank}>#{highlight.rank}</Text></View><Text style={styles.businessName}>{highlight.business_name}</Text><Text style={styles.secondary}>★ {highlight.rating.toFixed(1)} · {highlight.review_count} reviews</Text><Text style={styles.highlightBook}>Book</Text></Pressable>)}</ScrollView></>}
        <View style={styles.sectionHeader}><Text style={styles.sectionTitle}>Available today</Text><Text style={styles.muted}>Next few hours</Text></View>
        <View style={styles.list}>{visible.map((business) => <Pressable key={business.id} onPress={() => router.push({ pathname: '/business', params: { id: business.id } })} style={styles.businessCard}><View style={styles.businessImage}><Text style={styles.businessInitial}>{business.name.slice(0, 1)}</Text></View><View style={styles.businessMeta}><Text style={styles.businessName}>{business.name}</Text><Text style={styles.secondary}>{business.category} · {business.distance} · {business.price}</Text><Text style={styles.next}><Text style={styles.nextLabel}>Next free </Text>{business.next}</Text></View><Text style={styles.rating}>★ {business.rating}</Text></Pressable>)}</View>
        <View style={styles.sectionHeader}><Text style={styles.sectionTitle}>Perks near you</Text><Text style={styles.muted}>Save while you book</Text></View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.horizontalList}>{businesses.slice(0, 2).map((business) => <Pressable key={business.id} onPress={() => router.push('/business')} style={styles.perkCard}><Text style={styles.perkBadge}>+120 pts</Text><Text style={styles.perkName}>{business.name}</Text><Text style={styles.secondary}>10% off off-peak slots</Text></Pressable>)}</ScrollView>
        <View style={styles.sectionHeader}><Text style={styles.sectionTitle}>Book again</Text><Text style={styles.muted}>One tap rebook</Text></View>
        <Pressable onPress={() => router.push('/booking')} style={styles.rebookCard}><View style={styles.rebookAvatar}><Text style={styles.avatarText}>S</Text></View><View style={styles.businessMeta}><Text style={styles.businessName}>Solstice Studio</Text><Text style={styles.secondary}>Deep massage · last booked 2 weeks ago</Text></View><Text style={styles.rebookArrow}>↻</Text></Pressable>
        {featureFlags.map && <Pressable onPress={() => router.push('/map')} style={styles.mapToggle}><Text style={styles.mapIcon}>⌖</Text><Text style={styles.mapText}>Explore on map</Text></Pressable>}
        <View style={styles.quickLinks}><Pressable onPress={() => router.push('/perks')} style={styles.quickLink}><Text style={styles.quickIcon}>✦</Text><Text style={styles.quickText}>Perks</Text></Pressable><Pressable onPress={() => router.push('/waitlist')} style={styles.quickLink}><Text style={styles.quickIcon}>◷</Text><Text style={styles.quickText}>Waitlist</Text></Pressable><Pressable onPress={() => router.push('/profile')} style={styles.quickLink}><Text style={styles.quickIcon}>☻</Text><Text style={styles.quickText}>Profile</Text></Pressable></View>
        <Pressable onPress={() => router.push('/components')} style={styles.gallery}><Text style={styles.secondary}>View component gallery</Text></Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}

function createStyles(theme: ReturnType<typeof useTheme>['theme']) {
  return StyleSheet.create({
    safeArea: { flex: 1, backgroundColor: theme.bg }, content: { padding: 20, paddingTop: 12, paddingBottom: 32 }, header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }, headerActions: { flexDirection: 'row', alignItems: 'center', gap: 8 }, headerButton: { minHeight: 40, justifyContent: 'center', paddingHorizontal: 10 }, headerButtonText: { color: theme.primary, fontWeight: '700', fontSize: 12 }, greeting: { color: theme.textSecondary, fontSize: 14 }, brand: { color: theme.textPrimary, fontSize: 24, fontWeight: '700', marginTop: 3 }, avatar: { width: 48, height: 48, borderRadius: 24, backgroundColor: theme.surface2, alignItems: 'center', justifyContent: 'center' }, avatarText: { color: theme.textPrimary, fontWeight: '700' }, locationChip: { minHeight: 48, flexDirection: 'row', alignItems: 'center', backgroundColor: theme.primarySoft, borderRadius: 12, paddingHorizontal: 14, marginBottom: 12 }, locationIcon: { color: theme.primary, fontSize: 20, marginRight: 8 }, locationText: { color: theme.textPrimary, fontWeight: '600', flex: 1 }, chevron: { color: theme.primary, fontSize: 24 }, searchBox: { minHeight: 56, flexDirection: 'row', alignItems: 'center', borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, paddingHorizontal: 14 }, searchIcon: { color: theme.textMuted, fontSize: 26, marginRight: 8 }, searchInput: { flex: 1, color: theme.textPrimary, fontSize: 15 }, chips: { gap: 8, paddingVertical: 16 }, chip: { minHeight: 44, justifyContent: 'center', borderRadius: 12, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface2, paddingHorizontal: 14 }, chipSelected: { backgroundColor: theme.primarySoft, borderColor: theme.primary }, chipText: { color: theme.textSecondary, fontWeight: '600' }, chipTextSelected: { color: theme.textPrimary }, filterPanel: { padding: 14, borderRadius: 16, backgroundColor: theme.surface1, borderWidth: 1, borderColor: theme.border, marginBottom: 16 }, filterTitle: { color: theme.textPrimary, fontWeight: '700', marginBottom: 10 }, filterRow: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 8 }, filterText: { color: theme.textSecondary }, filterValue: { color: theme.perk, fontWeight: '700' }, sectionHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 8, marginBottom: 12 }, sectionTitle: { color: theme.textPrimary, fontSize: 18, fontWeight: '700' }, muted: { color: theme.textMuted, fontSize: 12, fontWeight: '600' }, list: { gap: 10, marginBottom: 12 }, businessCard: { minHeight: 92, flexDirection: 'row', alignItems: 'center', borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 12 }, businessImage: { width: 64, height: 64, borderRadius: 14, backgroundColor: theme.surface3, alignItems: 'center', justifyContent: 'center', marginRight: 12 }, businessInitial: { color: theme.primary, fontSize: 26, fontWeight: '700' }, businessMeta: { flex: 1 }, businessName: { color: theme.textPrimary, fontSize: 16, fontWeight: '700' }, secondary: { color: theme.textSecondary, fontSize: 13, marginTop: 3 }, next: { color: theme.perk, fontSize: 13, fontWeight: '700', marginTop: 6 }, nextLabel: { color: theme.textMuted, fontWeight: '500' }, rating: { color: theme.warning, fontSize: 12, fontWeight: '700', alignSelf: 'flex-start' }, horizontalList: { gap: 10, paddingBottom: 8 }, highlightCard: { width: 180, minHeight: 190, borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 12 }, highlightImage: { height: 86, borderRadius: 12, backgroundColor: theme.primarySoft, alignItems: 'center', justifyContent: 'center', marginBottom: 10 }, highlightRank: { color: theme.primary, fontSize: 24, fontWeight: '800' }, highlightBook: { color: theme.primary, fontWeight: '800', marginTop: 8 }, perkCard: { width: 190, minHeight: 112, borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, padding: 14 }, perkBadge: { color: theme.perk, fontWeight: '700', marginBottom: 14 }, perkName: { color: theme.textPrimary, fontWeight: '700' }, rebookCard: { minHeight: 72, flexDirection: 'row', alignItems: 'center', borderRadius: 16, backgroundColor: theme.surface1, borderWidth: 1, borderColor: theme.border, padding: 12 }, rebookAvatar: { width: 48, height: 48, borderRadius: 24, backgroundColor: theme.primarySoft, alignItems: 'center', justifyContent: 'center', marginRight: 12 }, rebookArrow: { color: theme.primary, fontSize: 26 }, mapToggle: { minHeight: 52, borderRadius: 16, backgroundColor: theme.surface2, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', marginTop: 16 }, mapIcon: { color: theme.primary, fontSize: 20, marginRight: 8 }, mapText: { color: theme.textPrimary, fontWeight: '700' }, quickLinks: { flexDirection: 'row', gap: 8, marginTop: 16 }, quickLink: { flex: 1, minHeight: 64, borderRadius: 16, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.surface1, alignItems: 'center', justifyContent: 'center' }, quickIcon: { color: theme.primary, fontSize: 20 }, quickText: { color: theme.textSecondary, fontSize: 12, fontWeight: '700', marginTop: 4 }, gallery: { minHeight: 48, alignItems: 'center', justifyContent: 'center', marginTop: 12 },
  });
}
