export interface Address {
  id: string;
  label: string;
  line1: string;
  city: string;
  lat: number;
  lng: number;
  is_default: boolean;
}

export interface MemorySummary {
  usual_dish: {
    dish_id: string;
    name: string;
    restaurant_id: string;
    restaurant_name: string;
    price: number;
    count: number;
  } | null;
  top_dishes: Array<{
    dish_id: string;
    name: string;
    restaurant_id: string;
    restaurant_name: string;
    price: number;
    count: number;
  }>;
  top_restaurants: Array<{
    restaurant_id: string;
    name: string;
    cuisine: string;
    count: number;
  }>;
  top_cuisines: string[];
  typical_budget: number | null;
  typical_spice: number;
  total_orders_tracked: number;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
  is_eval: boolean;
  city: string;
  diet: "veg" | "nonveg" | "jain" | "eggetarian";
  allergens: string[];
  default_budget: number | null;
  spice_preference: number;
  favourite_restaurant_ids: string[];
  favourite_dish_ids: string[];
  preferred_cuisines: string[];
  remembered_preferences: { summary?: MemorySummary };
  is_onboarded: boolean;
  addresses: Address[];
}

export interface Dish {
  id: string;
  dish_id: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city?: string;
  restaurant_is_open?: boolean;
  cuisine?: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  eta_minutes: number;
  distance_km?: number;
  rating: number;
  image_key?: string;
  safe_for_user?: boolean;
  safety_violations?: Array<{ code: string; message: string }>;
}

export interface Restaurant {
  id: string;
  restaurant_id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  data_safety_note?: string | null;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km: number;
  eta_minutes: number;
  matching_dish_count?: number;
  min_dish_price?: number;
  sample_dishes?: Dish[];
  is_favourite?: boolean;
}

export interface CartItem {
  id: string;
  dish_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  image_key?: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
  special_instructions: string;
  safe_for_user: boolean;
}

export interface BudgetStatus {
  budget: number | null;
  remaining_budget: number | null;
  within_budget: boolean;
  is_hard_budget: boolean;
  exceeded_by: number;
}

export interface Cart {
  cart_id: string;
  version: number;
  restaurant: Restaurant | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  distance_km: number;
  delivery_address: Partial<Address>;
  budget: BudgetStatus;
  requires_high_value_confirm: boolean;
  diet_compatible: boolean;
  allergen_warnings: Array<{ dish_id: string; dish_name: string; code: string; message: string }>;
  restaurant_is_open: boolean;
}

export interface OrderPreview {
  confirmation_id: string;
  cart_version: number;
  expires_at: string;
  expires_in_seconds: number;
  restaurant: Restaurant;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  distance_km: number;
  delivery_address: Partial<Address>;
  budget: BudgetStatus;
  requires_high_value_confirm: boolean;
  high_value_threshold: number;
  status: string;
  next_step: string;
}

export interface Order {
  order_id: string;
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  can_cancel: boolean;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  distance_km: number;
  delivery_address: Partial<Address>;
  special_notes: string;
  status_history: Array<{ status: string; timestamp: string; note: string }>;
  created_at: string;
  updated_at: string;
  cancelled_at: string | null;
  deduplicated?: boolean;
}

export interface ToolTrace {
  tool: string;
  status: "ok" | "error";
  duration_ms: number;
  input: Record<string, unknown>;
  output_summary: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  metadata?: {
    engine?: string;
    tool_traces?: ToolTrace[];
    dish_cards?: Dish[];
    order_preview?: OrderPreview | null;
    order_result?: Order | null;
    needs_clarification?: boolean;
    llm_fallback_reason?: string | null;
  };
  created_at?: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages?: ChatMessage[];
}

export interface GroupOrder {
  id: string;
  code: string;
  title: string;
  host_user_id: string;
  city: string;
  status: string;
  order_id: string | null;
  restaurant: { id: string; name: string; cuisine: string; is_open: boolean } | null;
  combined_constraints: { strictest_diet: string; combined_allergens: string[] };
  members: Array<{
    user_id: string;
    display_name: string;
    diet: string;
    allergens: string[];
    is_host: boolean;
    member_subtotal: number;
  }>;
  items: Array<{
    id: string;
    dish_id: string;
    name: string;
    veg_type: string;
    jain_friendly: boolean;
    allergens: string[];
    quantity: number;
    unit_price: number;
    line_total: number;
    added_by_user_id: string;
    added_by_name: string;
  }>;
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total: number;
}
