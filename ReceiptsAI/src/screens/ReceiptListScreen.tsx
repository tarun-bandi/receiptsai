import React, { useCallback } from 'react';
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useQuery } from '@tanstack/react-query';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { Receipt, RootStackParamList } from '../types';
import { receiptsApi } from '../services/api';
import { formatCents, formatDate, formatCardInfo } from '../utils/format';

type Nav = NativeStackNavigationProp<RootStackParamList>;

function ReceiptCard({ receipt }: { receipt: Receipt }) {
  const navigation = useNavigation<Nav>();

  return (
    <TouchableOpacity
      style={styles.card}
      onPress={() =>
        navigation.navigate('ReceiptDetail', { receiptId: receipt.id })
      }
      activeOpacity={0.7}
    >
      <View style={styles.cardHeader}>
        <Text style={styles.merchantName} numberOfLines={1}>
          {receipt.merchant_name}
        </Text>
        <Text style={styles.amount}>{formatCents(receipt.amount_cents)}</Text>
      </View>
      <View style={styles.cardFooter}>
        <Text style={styles.date}>{formatDate(receipt.transaction_at)}</Text>
        <Text style={styles.cardInfo}>
          {formatCardInfo(receipt.card_brand, receipt.card_last_four)}
        </Text>
      </View>
    </TouchableOpacity>
  );
}

export default function ReceiptListScreen() {
  const navigation = useNavigation<Nav>();

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['receipts'],
    queryFn: async () => {
      const { data } = await receiptsApi.list(1, 50);
      return data;
    },
  });

  const renderItem = useCallback(
    ({ item }: { item: Receipt }) => <ReceiptCard receipt={item} />,
    [],
  );

  if (isLoading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#1a1a2e" />
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <FlatList
        data={data?.receipts || []}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} />
        }
        ListEmptyComponent={
          <View style={styles.empty}>
            <Text style={styles.emptyIcon}>&#128463;</Text>
            <Text style={styles.emptyTitle}>No receipts yet</Text>
            <Text style={styles.emptySubtitle}>
              Scan a QR code at checkout to save your first digital receipt
            </Text>
          </View>
        }
      />

      <TouchableOpacity
        style={styles.scanButton}
        onPress={() => navigation.navigate('Scanner')}
        activeOpacity={0.85}
      >
        <Text style={styles.scanIcon}>+</Text>
        <Text style={styles.scanLabel}>Scan</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f7',
  },
  center: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f7',
  },
  list: {
    padding: 16,
    paddingBottom: 100,
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: 14,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06,
    shadowRadius: 4,
    elevation: 2,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  merchantName: {
    fontSize: 17,
    fontWeight: '600',
    color: '#1a1a2e',
    flex: 1,
    marginRight: 12,
  },
  amount: {
    fontSize: 17,
    fontWeight: '700',
    color: '#1a1a2e',
  },
  cardFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  date: {
    fontSize: 14,
    color: '#888',
  },
  cardInfo: {
    fontSize: 14,
    color: '#888',
  },
  empty: {
    alignItems: 'center',
    paddingTop: 80,
  },
  emptyIcon: {
    fontSize: 48,
    marginBottom: 16,
  },
  emptyTitle: {
    fontSize: 20,
    fontWeight: '600',
    color: '#1a1a2e',
    marginBottom: 8,
  },
  emptySubtitle: {
    fontSize: 15,
    color: '#888',
    textAlign: 'center',
    paddingHorizontal: 40,
  },
  scanButton: {
    position: 'absolute',
    bottom: 32,
    right: 20,
    backgroundColor: '#1a1a2e',
    borderRadius: 28,
    paddingVertical: 14,
    paddingHorizontal: 24,
    flexDirection: 'row',
    alignItems: 'center',
    shadowColor: '#1a1a2e',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 6,
  },
  scanIcon: {
    color: '#fff',
    fontSize: 20,
    fontWeight: '600',
    marginRight: 6,
  },
  scanLabel: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});
