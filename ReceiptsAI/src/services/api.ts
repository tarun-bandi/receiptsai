import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { TokenResponse, Receipt, ReceiptListResponse, User } from '../types';

const API_BASE_URL = __DEV__
  ? 'https://cornelius-boggish-scrappily.ngrok-free.dev'
  : 'https://api.receiptsai.app';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
});

// Request interceptor: attach JWT
api.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const token = await AsyncStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: handle 401 with refresh
api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = await AsyncStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const { data } = await axios.post<TokenResponse>(
            `${API_BASE_URL}/api/auth/refresh`,
            { refresh_token: refreshToken },
          );
          await AsyncStorage.setItem('access_token', data.access_token);
          await AsyncStorage.setItem('refresh_token', data.refresh_token);
          originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
          return api(originalRequest);
        } catch {
          await AsyncStorage.multiRemove(['access_token', 'refresh_token']);
        }
      }
    }
    return Promise.reject(error);
  },
);

// Auth
export const authApi = {
  register: (email: string, password: string, displayName?: string) =>
    api.post<TokenResponse>('/api/auth/register', {
      email,
      password,
      display_name: displayName,
    }),

  login: (email: string, password: string) =>
    api.post<TokenResponse>('/api/auth/login', { email, password }),

  appleSignIn: (identityToken: string, displayName?: string) =>
    api.post<TokenResponse>('/api/auth/apple', {
      identity_token: identityToken,
      display_name: displayName,
    }),

  me: () => api.get<User>('/api/auth/me'),
};

// Receipts
export const receiptsApi = {
  list: (page = 1, perPage = 20) =>
    api.get<ReceiptListResponse>('/api/receipts', {
      params: { page, per_page: perPage },
    }),

  getByToken: (token: string) =>
    api.get<Receipt>(`/api/receipts/token/${token}`),

  getById: (id: string) => api.get<Receipt>(`/api/receipts/${id}`),

  claim: (receiptId: string) =>
    api.post<Receipt>(`/api/receipts/${receiptId}/claim`),
};

export default api;
