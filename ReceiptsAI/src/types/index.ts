export interface User {
  id: string;
  email?: string;
  display_name?: string;
  created_at: string;
}

export interface ReceiptLineItem {
  id: string;
  name: string;
  quantity: number;
  unit_price_cents: number;
  total_cents: number;
}

export interface Receipt {
  id: string;
  token: string;
  merchant_name: string;
  provider: string;
  amount_cents: number;
  tax_cents: number;
  tip_cents: number;
  card_brand?: string;
  card_last_four?: string;
  transaction_at: string;
  claimed_at?: string;
  pdf_s3_key?: string;
  line_items: ReceiptLineItem[];
}

export interface ReceiptListResponse {
  receipts: Receipt[];
  total: number;
  page: number;
  per_page: number;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export type RootStackParamList = {
  Welcome: undefined;
  Main: undefined;
  Scanner: undefined;
  ReceiptDetail: { receiptId?: string; token?: string };
};

export type MainTabParamList = {
  Receipts: undefined;
  Settings: undefined;
};
