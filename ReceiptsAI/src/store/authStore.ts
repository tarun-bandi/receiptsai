import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { User } from '../types';
import { authApi } from '../services/api';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName?: string) => Promise<void>;
  appleSignIn: (identityToken: string, displayName?: string) => Promise<void>;
  loadUser: () => Promise<void>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,

  login: async (email, password) => {
    const { data } = await authApi.login(email, password);
    await AsyncStorage.setItem('access_token', data.access_token);
    await AsyncStorage.setItem('refresh_token', data.refresh_token);
    const { data: user } = await authApi.me();
    set({ user, isAuthenticated: true });
  },

  register: async (email, password, displayName) => {
    const { data } = await authApi.register(email, password, displayName);
    await AsyncStorage.setItem('access_token', data.access_token);
    await AsyncStorage.setItem('refresh_token', data.refresh_token);
    const { data: user } = await authApi.me();
    set({ user, isAuthenticated: true });
  },

  appleSignIn: async (identityToken, displayName) => {
    const { data } = await authApi.appleSignIn(identityToken, displayName);
    await AsyncStorage.setItem('access_token', data.access_token);
    await AsyncStorage.setItem('refresh_token', data.refresh_token);
    const { data: user } = await authApi.me();
    set({ user, isAuthenticated: true });
  },

  loadUser: async () => {
    try {
      const token = await AsyncStorage.getItem('access_token');
      if (token) {
        const { data: user } = await authApi.me();
        set({ user, isAuthenticated: true, isLoading: false });
      } else {
        set({ isLoading: false });
      }
    } catch {
      await AsyncStorage.multiRemove(['access_token', 'refresh_token']);
      set({ user: null, isAuthenticated: false, isLoading: false });
    }
  },

  logout: async () => {
    await AsyncStorage.multiRemove(['access_token', 'refresh_token']);
    set({ user: null, isAuthenticated: false });
  },
}));
