import React from 'react';
import {
  View,
  Text,
  ScrollView,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  Linking,
} from 'react-native';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { RootStackParamList } from '../types';
import { receiptsApi } from '../services/api';
import { formatCents, formatDateTime, formatCardInfo } from '../utils/format';
import { useAuthStore } from '../store/authStore';

type Props = NativeStackScreenProps<RootStackParamList, 'ReceiptDetail'>;

export default function ReceiptDetailScreen({ route, navigation }: Props) {
  const { receiptId, token } = route.params;
  const { isAuthenticated } = useAuthStore();
  const queryClient = useQueryClient();

  const { data: receipt, isLoading } = useQuery({
    queryKey: ['receipt', receiptId || token],
    queryFn: async () => {
      if (token) {
        const { data } = await receiptsApi.getByToken(token);
        return data;
      }
      const { data } = await receiptsApi.getById(receiptId!);
      return data;
    },
  });

  const claimMutation = useMutation({
    mutationFn: (id: string) => receiptsApi.claim(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['receipts'] });
      queryClient.invalidateQueries({ queryKey: ['receipt', receiptId || token] });
      Alert.alert('Saved', 'Receipt added to your wallet.');
    },
    onError: (error: any) => {
      const message = error?.response?.data?.detail || 'Could not claim receipt.';
      Alert.alert('Error', message);
    },
  });

  if (isLoading || !receipt) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#1a1a2e" />
      </View>
    );
  }

  const showClaim = isAuthenticated && !receipt.claimed_at && token;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.header}>
        <Text style={styles.merchantName}>{receipt.merchant_name}</Text>
        <Text style={styles.date}>{formatDateTime(receipt.transaction_at)}</Text>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Items</Text>
        {receipt.line_items.map((item) => (
          <View key={item.id} style={styles.lineItem}>
            <View style={styles.lineItemLeft}>
              <Text style={styles.itemName}>{item.name}</Text>
              {item.quantity > 1 && (
                <Text style={styles.itemQty}>
                  {item.quantity} x {formatCents(item.unit_price_cents)}
                </Text>
              )}
            </View>
            <Text style={styles.itemTotal}>{formatCents(item.total_cents)}</Text>
          </View>
        ))}
      </View>

      <View style={styles.divider} />

      <View style={styles.totals}>
        <TotalRow label="Subtotal" value={receipt.amount_cents - receipt.tax_cents - receipt.tip_cents} />
        {receipt.tax_cents > 0 && (
          <TotalRow label="Tax" value={receipt.tax_cents} />
        )}
        {receipt.tip_cents > 0 && (
          <TotalRow label="Tip" value={receipt.tip_cents} />
        )}
        <View style={styles.totalRow}>
          <Text style={styles.totalLabel}>Total</Text>
          <Text style={styles.totalValue}>{formatCents(receipt.amount_cents)}</Text>
        </View>
      </View>

      <View style={styles.divider} />

      <View style={styles.paymentInfo}>
        <Text style={styles.paymentLabel}>Payment Method</Text>
        <Text style={styles.paymentValue}>
          {formatCardInfo(receipt.card_brand, receipt.card_last_four)}
        </Text>
      </View>

      {showClaim && (
        <TouchableOpacity
          style={styles.claimButton}
          onPress={() => claimMutation.mutate(receipt.id)}
          disabled={claimMutation.isPending}
        >
          {claimMutation.isPending ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.claimText}>Save to My Receipts</Text>
          )}
        </TouchableOpacity>
      )}

      {receipt.pdf_s3_key && (
        <TouchableOpacity
          style={styles.pdfButton}
          onPress={() => {
            const baseUrl = __DEV__
              ? 'https://cornelius-boggish-scrappily.ngrok-free.dev'
              : 'https://api.receiptsai.app';
            Linking.openURL(`${baseUrl}/api/receipts/${receipt.id}/pdf`);
          }}
        >
          <Text style={styles.pdfButtonText}>Download PDF</Text>
        </TouchableOpacity>
      )}
    </ScrollView>
  );
}

function TotalRow({ label, value }: { label: string; value: number }) {
  return (
    <View style={styles.subtotalRow}>
      <Text style={styles.subtotalLabel}>{label}</Text>
      <Text style={styles.subtotalValue}>{formatCents(value)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f7',
  },
  content: {
    padding: 20,
  },
  center: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f7',
  },
  header: {
    backgroundColor: '#fff',
    borderRadius: 14,
    padding: 20,
    marginBottom: 16,
    alignItems: 'center',
  },
  merchantName: {
    fontSize: 22,
    fontWeight: '700',
    color: '#1a1a2e',
    marginBottom: 4,
  },
  date: {
    fontSize: 14,
    color: '#888',
  },
  section: {
    backgroundColor: '#fff',
    borderRadius: 14,
    padding: 16,
  },
  sectionTitle: {
    fontSize: 13,
    fontWeight: '600',
    color: '#888',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginBottom: 12,
  },
  lineItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    paddingVertical: 8,
  },
  lineItemLeft: {
    flex: 1,
    marginRight: 12,
  },
  itemName: {
    fontSize: 16,
    color: '#1a1a2e',
  },
  itemQty: {
    fontSize: 13,
    color: '#888',
    marginTop: 2,
  },
  itemTotal: {
    fontSize: 16,
    color: '#1a1a2e',
    fontWeight: '500',
  },
  divider: {
    height: 1,
    backgroundColor: '#e8e8ec',
    marginVertical: 16,
  },
  totals: {
    backgroundColor: '#fff',
    borderRadius: 14,
    padding: 16,
  },
  subtotalRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  subtotalLabel: {
    fontSize: 15,
    color: '#666',
  },
  subtotalValue: {
    fontSize: 15,
    color: '#666',
  },
  totalRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 6,
    marginTop: 4,
  },
  totalLabel: {
    fontSize: 18,
    fontWeight: '700',
    color: '#1a1a2e',
  },
  totalValue: {
    fontSize: 18,
    fontWeight: '700',
    color: '#1a1a2e',
  },
  paymentInfo: {
    backgroundColor: '#fff',
    borderRadius: 14,
    padding: 16,
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  paymentLabel: {
    fontSize: 15,
    color: '#666',
  },
  paymentValue: {
    fontSize: 15,
    fontWeight: '600',
    color: '#1a1a2e',
  },
  claimButton: {
    backgroundColor: '#4a6cf7',
    borderRadius: 14,
    height: 52,
    justifyContent: 'center',
    alignItems: 'center',
    marginTop: 24,
  },
  claimText: {
    color: '#fff',
    fontSize: 17,
    fontWeight: '600',
  },
  pdfButton: {
    backgroundColor: '#fff',
    borderRadius: 14,
    height: 52,
    justifyContent: 'center',
    alignItems: 'center',
    marginTop: 12,
    borderWidth: 1,
    borderColor: '#e0e0e0',
  },
  pdfButtonText: {
    color: '#1a1a2e',
    fontSize: 17,
    fontWeight: '600',
  },
});
