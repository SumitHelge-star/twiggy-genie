"use client";

import { create } from "zustand";
import { api, ApiError } from "@/lib/api";
import type { Cart, Conversation, User } from "@/lib/types";

export interface ToastItem {
  id: string;
  message: string;
  tone: "success" | "error" | "info";
}

interface AppState {
  token: string | null;
  user: User | null;
  authChecked: boolean;
  cart: Cart | null;
  conversations: Conversation[];
  activeConversationId: string | null;
  sidebarOpen: boolean;
  mobileSidebarOpen: boolean;
  mobileCartOpen: boolean;
  darkMode: boolean;
  voiceTtsEnabled: boolean;
  toasts: ToastItem[];

  hydrateAuth: () => Promise<void>;
  setAuth: (token: string, user: User) => void;
  clearAuth: () => void;
  setUser: (user: User) => void;
  refreshCart: () => Promise<void>;
  addToCart: (dishId: string, quantity?: number, replaceRestaurant?: boolean) => Promise<boolean>;
  updateCartItem: (dishId: string, quantity: number) => Promise<void>;
  removeCartItem: (dishId: string) => Promise<void>;
  clearCart: () => Promise<void>;
  refreshConversations: () => Promise<void>;
  setActiveConversationId: (id: string | null) => void;
  toggleSidebar: () => void;
  setMobileSidebarOpen: (open: boolean) => void;
  setMobileCartOpen: (open: boolean) => void;
  toggleDarkMode: () => void;
  toggleVoiceTts: () => void;
  pushToast: (message: string, tone?: "success" | "error" | "info") => void;
  dismissToast: (id: string) => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  token: null,
  user: null,
  authChecked: false,
  cart: null,
  conversations: [],
  activeConversationId: null,
  sidebarOpen: true,
  mobileSidebarOpen: false,
  mobileCartOpen: false,
  darkMode: false,
  voiceTtsEnabled: false,
  toasts: [],

  hydrateAuth: async () => {
    if (typeof window === "undefined") return;
    const savedTheme = localStorage.getItem("twiggy_theme");
    const isDark = savedTheme === "dark";
    document.documentElement.classList.toggle("dark", isDark);
    const savedToken = localStorage.getItem("twiggy_token");
    const savedTts = localStorage.getItem("twiggy_tts") === "true";

    if (!savedToken) {
      set({ token: null, user: null, authChecked: true, darkMode: isDark, voiceTtsEnabled: savedTts });
      return;
    }

    try {
      const user = await api.me();
      set({ token: savedToken, user, authChecked: true, darkMode: isDark, voiceTtsEnabled: savedTts });
      await Promise.all([get().refreshCart(), get().refreshConversations()]);
    } catch {
      localStorage.removeItem("twiggy_token");
      set({ token: null, user: null, authChecked: true, darkMode: isDark, voiceTtsEnabled: savedTts });
    }
  },

  setAuth: (token, user) => {
    if (typeof window !== "undefined") {
      localStorage.setItem("twiggy_token", token);
    }
    set({ token, user, authChecked: true });
    get().refreshCart();
    get().refreshConversations();
  },

  clearAuth: () => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("twiggy_token");
    }
    set({ token: null, user: null, cart: null, conversations: [], activeConversationId: null });
  },

  setUser: (user) => set({ user }),

  refreshCart: async () => {
    if (!get().token) return;
    try {
      const cart = await api.getCart();
      set({ cart });
    } catch {
      // ignore transient error
    }
  },

  addToCart: async (dishId, quantity = 1, replaceRestaurant = false) => {
    try {
      const cart = await api.addToCart({ dish_id: dishId, quantity, replace_restaurant: replaceRestaurant });
      set({ cart });
      get().pushToast("Added to cart", "success");
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.code === "DIFFERENT_RESTAURANT") {
        const ok = window.confirm(`${err.message}\n\nReplace your current cart with this restaurant?`);
        if (ok) {
          return get().addToCart(dishId, quantity, true);
        }
        return false;
      }
      get().pushToast(err instanceof Error ? err.message : "Could not add item", "error");
      return false;
    }
  },

  updateCartItem: async (dishId, quantity) => {
    try {
      const cart = await api.updateCartItem(dishId, quantity);
      set({ cart });
    } catch (err) {
      get().pushToast(err instanceof Error ? err.message : "Could not update quantity", "error");
    }
  },

  removeCartItem: async (dishId) => {
    try {
      const cart = await api.removeCartItem(dishId);
      set({ cart });
      get().pushToast("Item removed", "info");
    } catch (err) {
      get().pushToast(err instanceof Error ? err.message : "Could not remove item", "error");
    }
  },

  clearCart: async () => {
    try {
      const cart = await api.clearCart();
      set({ cart });
      get().pushToast("Cart cleared", "info");
    } catch (err) {
      get().pushToast(err instanceof Error ? err.message : "Could not clear cart", "error");
    }
  },

  refreshConversations: async () => {
    if (!get().token) return;
    try {
      const { conversations } = await api.listConversations();
      set({ conversations });
    } catch {
      // ignore
    }
  },

  setActiveConversationId: (id) => set({ activeConversationId: id }),
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  setMobileSidebarOpen: (open) => set({ mobileSidebarOpen: open }),
  setMobileCartOpen: (open) => set({ mobileCartOpen: open }),

  toggleDarkMode: () => {
    const next = !get().darkMode;
    if (typeof window !== "undefined") {
      document.documentElement.classList.toggle("dark", next);
      localStorage.setItem("twiggy_theme", next ? "dark" : "light");
    }
    set({ darkMode: next });
  },

  toggleVoiceTts: () => {
    const next = !get().voiceTtsEnabled;
    if (typeof window !== "undefined") {
      localStorage.setItem("twiggy_tts", String(next));
    }
    set({ voiceTtsEnabled: next });
  },

  pushToast: (message, tone = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    set((s) => ({ toasts: [...s.toasts.slice(-3), { id, message, tone }] }));
    setTimeout(() => get().dismissToast(id), 3200);
  },

  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
