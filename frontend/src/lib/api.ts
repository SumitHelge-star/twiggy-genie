import type {
  Address,
  Cart,
  Conversation,
  Dish,
  GroupOrder,
  MemorySummary,
  Order,
  OrderPreview,
  Restaurant,
  User,
} from "./types";

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
export const MCP_URL = process.env.NEXT_PUBLIC_MCP_URL || `${API_BASE}/mcp`;

export class ApiError extends Error {
  code: string;
  status: number;
  alternatives?: Dish[];
  details?: Record<string, unknown>;

  constructor(
    message: string,
    status: number,
    code = "API_ERROR",
    details?: Record<string, unknown>,
    alternatives?: Dish[]
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
    this.alternatives = alternatives;
  }
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("twiggy_token");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let payload: Record<string, unknown> = {};
    try {
      payload = await res.json();
    } catch {
      payload = { message: res.statusText };
    }
    throw new ApiError(
      String(payload.message || payload.detail || "Request failed"),
      res.status,
      String(payload.code || "HTTP_ERROR"),
      (payload.details as Record<string, unknown>) || undefined,
      (payload.alternatives as Dish[]) || undefined
    );
  }
  return (await res.json()) as T;
}

export const api = {
  // Auth
  register: (body: {
    name: string;
    email: string;
    password: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget?: number | null;
  }) => request<{ access_token: string; user: User }>("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body: { email: string; password: string }) =>
    request<{ access_token: string; user: User }>("/api/auth/login", { method: "POST", body: JSON.stringify(body) }),
  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),
  me: () => request<User>("/api/auth/me"),

  // Profile & Memory
  updateProfile: (body: Partial<User> & { default_budget?: number | null }) =>
    request<User>("/api/users/profile", { method: "PATCH", body: JSON.stringify(body) }),
  addAddress: (body: Omit<Address, "id" | "lat" | "lng"> & { lat?: number; lng?: number }) =>
    request<Address>("/api/users/addresses", { method: "POST", body: JSON.stringify(body) }),
  deleteAddress: (id: string) => request<{ ok: boolean }>(`/api/users/addresses/${id}`, { method: "DELETE" }),
  getFavourites: () => request<{ restaurants: Restaurant[]; dishes: Dish[] }>("/api/users/favourites"),
  toggleFavRestaurant: (id: string) =>
    request<{ restaurant_id: string; is_favourite: boolean; favourite_restaurant_ids: string[] }>(
      `/api/users/favourites/restaurants/${id}`,
      { method: "POST" }
    ),
  toggleFavDish: (id: string) =>
    request<{ dish_id: string; is_favourite: boolean; favourite_dish_ids: string[] }>(
      `/api/users/favourites/dishes/${id}`,
      { method: "POST" }
    ),
  getMemory: () => request<{ memory: MemorySummary }>("/api/users/memory"),
  clearMemory: () => request<{ ok: boolean; memory: MemorySummary }>("/api/users/memory", { method: "DELETE" }),

  // Catalog
  meta: () => request<{ cities: string[]; cuisines: string[]; diets: string[]; allergens: string[] }>("/api/meta"),
  restaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== false) sp.set(k, String(v));
    });
    return request<{ city: string; total: number; restaurants: Restaurant[] }>(`/api/restaurants?${sp.toString()}`);
  },
  restaurant: (id: string) => request<Restaurant>(`/api/restaurants/${id}`),
  menu: (id: string, params: Record<string, string | number | boolean | undefined> = {}) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== false) sp.set(k, String(v));
    });
    const qs = sp.toString();
    return request<{ restaurant: Restaurant; dish_count: number; dishes: Dish[] }>(
      `/api/restaurants/${id}/menu${qs ? `?${qs}` : ""}`
    );
  },
  contextualRecommendations: () =>
    request<{
      meal_period: string;
      greeting: string;
      subtitle: string;
      cuisine_focus: string;
      city: string;
      dishes: Dish[];
    }>("/api/recommendations/contextual"),

  // Cart
  getCart: (hardBudget?: number) =>
    request<Cart>(`/api/cart${hardBudget ? `?hard_budget=${hardBudget}` : ""}`),
  addToCart: (body: { dish_id: string; quantity?: number; replace_restaurant?: boolean; special_instructions?: string }) =>
    request<Cart>("/api/cart/items", { method: "POST", body: JSON.stringify(body) }),
  updateCartItem: (dishId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${dishId}`, { method: "PATCH", body: JSON.stringify({ quantity }) }),
  removeCartItem: (dishId: string) =>
    request<Cart>(`/api/cart/items/${dishId}`, { method: "DELETE" }),
  clearCart: () => request<Cart>("/api/cart", { method: "DELETE" }),

  // Orders
  previewOrder: (body: { address_id?: string; special_notes?: string; hard_budget?: number } = {}) =>
    request<OrderPreview>("/api/orders/preview", { method: "POST", body: JSON.stringify(body) }),
  placeOrder: (body: { confirmation_id: string; high_value_confirmed?: boolean; idempotency_key?: string }) =>
    request<Order>("/api/orders", { method: "POST", body: JSON.stringify(body) }),
  listOrders: () => request<{ orders: Order[] }>("/api/orders"),
  trackOrder: (id: string) => request<Order>(`/api/orders/${id}`),
  cancelOrder: (id: string, reason = "") =>
    request<Order>(`/api/orders/${id}/cancel`, { method: "POST", body: JSON.stringify({ reason }) }),

  // Chat
  listConversations: () => request<{ conversations: Conversation[] }>("/api/chat/conversations"),
  createConversation: (title = "New order chat") =>
    request<Conversation>("/api/chat/conversations", { method: "POST", body: JSON.stringify({ title }) }),
  getConversation: (id: string) => request<Conversation>(`/api/chat/conversations/${id}`),
  deleteConversation: (id: string) =>
    request<{ ok: boolean }>(`/api/chat/conversations/${id}`, { method: "DELETE" }),

  // Groups
  listGroups: () => request<{ groups: GroupOrder[] }>("/api/groups"),
  createGroup: (body: { title: string; city?: string; restaurant_id?: string }) =>
    request<GroupOrder>("/api/groups", { method: "POST", body: JSON.stringify(body) }),
  getGroup: (code: string) => request<GroupOrder>(`/api/groups/${code}`),
  joinGroup: (code: string) => request<GroupOrder>(`/api/groups/${code}/join`, { method: "POST" }),
  addGroupItem: (code: string, body: { dish_id: string; quantity: number }) =>
    request<GroupOrder>(`/api/groups/${code}/items`, { method: "POST", body: JSON.stringify(body) }),
  checkoutGroup: (code: string) => request<OrderPreview>(`/api/groups/${code}/checkout`, { method: "POST" }),
};

export interface StreamCallbacks {
  signal?: AbortSignal;
  onConversation?: (data: { conversation_id: string; title: string }) => void;
  onStatus?: (data: { text: string }) => void;
  onToolTrace?: (trace: import("./types").ToolTrace) => void;
  onDishCards?: (dishes: Dish[]) => void;
  onOrderPreview?: (preview: OrderPreview) => void;
  onOrderResult?: (order: Order) => void;
  onDelta?: (text: string) => void;
  onDone?: (data: { conversation_id: string; message_id: string; engine: string; tool_count: number }) => void;
  onError?: (message: string) => void;
}

export async function streamChat(
  message: string,
  conversationId: string | null,
  callbacks: StreamCallbacks
) {
  const token = getToken();
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, conversation_id: conversationId }),
    signal: callbacks.signal,
  });

  if (!res.ok || !res.body) {
    callbacks.onError?.(`Chat request failed (${res.status}).`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split(/\r?\n\r?\n/);
    buffer = chunks.pop() || "";

    for (const raw of chunks) {
      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of raw.split(/\r?\n/)) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (!dataLines.length) continue;
      try {
        const parsed = JSON.parse(dataLines.join("\n"));
        if (eventName === "conversation") callbacks.onConversation?.(parsed);
        else if (eventName === "status") callbacks.onStatus?.(parsed);
        else if (eventName === "tool_trace") callbacks.onToolTrace?.(parsed);
        else if (eventName === "dish_cards") callbacks.onDishCards?.(parsed);
        else if (eventName === "order_preview") callbacks.onOrderPreview?.(parsed);
        else if (eventName === "order_result") callbacks.onOrderResult?.(parsed);
        else if (eventName === "delta") callbacks.onDelta?.(parsed.text || "");
        else if (eventName === "done") callbacks.onDone?.(parsed);
        else if (eventName === "error") callbacks.onError?.(parsed.message || "Error");
      } catch {
        // Ignore malformed SSE chunk
      }
    }
  }
}
