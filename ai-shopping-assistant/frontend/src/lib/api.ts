export type AuthResponse = {
  token: {
    access_token: string;
    token_type: string;
  };
  user: {
    customer_id: string;
    email: string;
    full_name: string;
    demographics: Record<string, unknown>;
    preferences: Record<string, unknown>;
    wishlist_items: string[];
  };
};

export type ProductRecommendation = {
  product_id: string;
  name: string;
  brand: string;
  category: string;
  price: number;
  discounted_price: number;
  match_score: number;
  reasoning: string;
  attributes: Record<string, string>;
  emi_available: boolean;
  stock_quantity: number;
  dynamic_discount_percent?: number;
  price_tag?: string;
  ab_variant?: string;
  rating?: number;
  delivery_time_days?: number;
  return_policy_days?: number;
  image_match_score?: number | null;
};

type ProductOut = {
  product_id: string;
  name: string;
  brand: string;
  category: string;
  price: number;
  rating: number;
  stock_quantity: number;
  attributes: Record<string, string>;
  emi_available: boolean;
  discount_percent: number;
};

export type CartSummary = {
  customer_id: string;
  items: Array<{
    cart_item_id: number;
    product_id: string;
    name: string;
    category: string;
    brand: string;
    quantity: number;
    unit_price: number;
    subtotal: number;
    stock_quantity: number;
    rating: number;
  }>;
  total_items: number;
  total_amount: number;
};

export type ChatResponse = {
  response_text: string;
  intent: string;
  products: ProductRecommendation[];
  suggested_actions: Array<{ type: string; label: string; payload: Record<string, unknown> }>;
  follow_up_questions: string[];
  cart: CartSummary | null;
  agent_confidence: number;
  metadata: Record<string, unknown>;
};

type ConversationContext = {
  current_page: string;
  previous_query: string | null;
  cart_value: number;
  intent_history: string[];
  comparison_ids: string[];
};

const browserHost =
  typeof window !== "undefined" && window.location.hostname
    ? window.location.hostname
    : "127.0.0.1";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? `http://${browserHost}:8000/api/v1`;

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {})
    }
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "Request failed");
  }

  return response.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password })
    }),
  fetchProducts: async (token: string) => {
    return request<ProductRecommendation[]>("/products/priced?limit=24", {}, token);
  },
  fetchCart: (token: string) => request<CartSummary>("/cart", {}, token),
  queryChat: (token: string, payload: { session_id: string; customer_id: string; message: string; language: string; context: ConversationContext }) =>
    request<ChatResponse>(
      "/chat/query",
      {
        method: "POST",
        body: JSON.stringify(payload)
      },
      token
    ),
  addToCart: (token: string, productId: string, quantity = 1) =>
    request<CartSummary>(
      "/cart/items",
      {
        method: "POST",
        body: JSON.stringify({ product_id: productId, quantity })
      },
      token
    ),
  removeFromCart: (token: string, cartItemId: number) =>
    request<CartSummary>(
      `/cart/items/${cartItemId}`,
      {
        method: "DELETE"
      },
      token
    ),
  compareProducts: (token: string, productIds: string[]) =>
    request<{ summary: string; compared_products: ProductOut[] }>("/products/compare", {
      method: "POST",
      body: JSON.stringify({ product_ids: productIds })
    }, token),
  optimizeCart: (token: string) =>
    request<{
      cart: CartSummary;
      bundles: Array<{
        bundle_id: string;
        products: ProductRecommendation[];
        bundle_price: number;
        savings: number;
        reason: string;
      }>;
      optimization: { suggestions: string[]; total: number };
    }>("/cart/optimize", {}, token),
  recoveryStatus: (token: string) =>
    request<{ abandoned: boolean; recovery_discount_pct: number; message: string }>("/cart/recovery", {}, token),
  personalization: (token: string) =>
    request<{
      total_events: number;
      preferred_categories: string[];
      recent_queries: string[];
      inferred_preferences: Record<string, string>;
    }>("/analytics/personalization", {}, token),
  imageSearch: async (token: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch(`${API_BASE_URL}/analytics/image-search`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body
    });
    if (!response.ok) {
      throw new Error(await response.text());
    }
    return response.json() as Promise<{
      image_features: { dominant_colours: string[]; brightness: string; suggested_categories: string[] };
      matches: ProductRecommendation[];
      total_results: number;
    }>;
  },
  transcribeVoice: async (token: string, audio: Blob) => {
    const body = new FormData();
    body.append("file", audio, "voice.webm");
    const response = await fetch(`${API_BASE_URL}/voice/transcribe`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body
    });
    if (!response.ok) {
      throw new Error(await response.text());
    }
    return response.json() as Promise<{ text: string; language: string }>;
  },
  synthesizeVoice: async (token: string, text: string, language = "english") => {
    const response = await fetch(`${API_BASE_URL}/voice/synthesize`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ text, language })
    });
    if (!response.ok) {
      throw new Error(await response.text());
    }
    return response.blob();
  }
};

export function websocketUrl(sessionId: string, token: string): string {
  const defaultScheme = typeof window !== "undefined" && window.location.protocol === "https:" ? "wss" : "ws";
  const base = (
    import.meta.env.VITE_WS_BASE_URL ?? `${defaultScheme}://${browserHost}:8000/api/v1/chat/ws`
  ).replace(/\/$/, "");
  return `${base}/${sessionId}?token=${token}`;
}
