import { useEffect, useMemo, useState } from "react";
import { AnalyticsDashboard } from "./components/AnalyticsDashboard";
import { CartPanel } from "./components/CartPanel";
import { ChatPanel } from "./components/ChatPanel";
import { LoginForm } from "./components/LoginForm";
import { ProductList } from "./components/ProductList";
import { useChatSocket } from "./hooks/useChatSocket";
import { api, AuthResponse, CartSummary, ProductRecommendation } from "./lib/api";

function App() {
  const [email, setEmail] = useState("demo@shop.com");
  const [password, setPassword] = useState("Demo@123");
  const [auth, setAuth] = useState<AuthResponse | null>(null);
  const [catalog, setCatalog] = useState<ProductRecommendation[]>([]);
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"chat" | "analytics">("chat");
  const [comparisonSummary, setComparisonSummary] = useState<string | null>(null);
  const [imageSearchSummary, setImageSearchSummary] = useState<string | null>(null);
  const [optimization, setOptimization] = useState<{ suggestions: string[]; total: number } | null>(null);
  const [bundles, setBundles] = useState<Array<{ bundle_id: string; bundle_price: number; savings: number; reason: string }>>([]);
  const [recovery, setRecovery] = useState<{ abandoned: boolean; recovery_discount_pct: number; message: string } | null>(null);
  const [personalization, setPersonalization] = useState<{ total_events: number; preferred_categories: string[]; recent_queries: string[] } | null>(null);

  const sessionId = useMemo(() => `sess-${crypto.randomUUID()}`, []);
  const { latestResponse, connected, transport, sendMessage } = useChatSocket(sessionId, auth?.token.access_token ?? null);

  useEffect(() => {
    if (!auth) {
      return;
    }
    api.fetchProducts(auth.token.access_token).then(setCatalog).catch(console.error);
    api.fetchCart(auth.token.access_token).then(setCart).catch(console.error);
    api.personalization(auth.token.access_token).then(setPersonalization).catch(console.error);
  }, [auth]);

  useEffect(() => {
    if (latestResponse?.cart) {
      setCart(latestResponse.cart);
    }
    if (latestResponse?.products?.length) {
      setCatalog(latestResponse.products);
    }
  }, [latestResponse]);

  async function handleLogin() {
    try {
      setLoading(true);
      setError(null);
      const response = await api.login(email, password);
      setAuth(response);
    } catch (loginError) {
      setError(loginError instanceof Error ? loginError.message : "Unable to login");
    } finally {
      setLoading(false);
    }
  }

  async function handleAddToCart(productId: string) {
    if (!auth) {
      return;
    }
    const updatedCart = await api.addToCart(auth.token.access_token, productId);
    setCart(updatedCart);
  }

  async function handleAddOneInCart(productId: string) {
    if (!auth) {
      return;
    }
    const updatedCart = await api.addToCart(auth.token.access_token, productId, 1);
    setCart(updatedCart);
  }

  async function handleRemoveFromCart(cartItemId: number) {
    if (!auth) {
      return;
    }
    const updatedCart = await api.removeFromCart(auth.token.access_token, cartItemId);
    setCart(updatedCart);
  }

  async function handleCompare(productIds: string[]) {
    if (!auth) return;
    const response = await api.compareProducts(auth.token.access_token, productIds);
    setComparisonSummary(response.summary);
  }

  async function handleImageSearch(file: File) {
    if (!auth) return;
    setImageSearchSummary("Searching visual matches...");
    const response = await api.imageSearch(auth.token.access_token, file);
    setCatalog(response.matches);
    setImageSearchSummary(
      `Image search found ${response.total_results} matches from ${response.image_features.dominant_colours.join(", ")} tones.`
    );
  }

  async function handleOptimizeCart() {
    if (!auth) return;
    const response = await api.optimizeCart(auth.token.access_token);
    setOptimization(response.optimization);
    setBundles(response.bundles);
  }

  async function handleRecovery() {
    if (!auth) return;
    setRecovery(await api.recoveryStatus(auth.token.access_token));
  }

  if (!auth) {
    return (
      <main className="min-h-screen px-6 py-16">
        <LoginForm
          email={email}
          password={password}
          loading={loading}
          error={error}
          onEmailChange={setEmail}
          onPasswordChange={setPassword}
          onSubmit={handleLogin}
        />
      </main>
    );
  }

  return (
    <main className="min-h-screen px-6 py-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col gap-4 rounded-3xl border border-white/60 bg-white/80 p-8 shadow-xl backdrop-blur lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-sm uppercase tracking-[0.3em] text-leaf">Infosys Retail Capstone</p>
            <h1 className="mt-3 font-display text-5xl text-ink">Intelligent Shopping Assistant</h1>
            <p className="mt-3 max-w-3xl text-sm text-slate-600">
              Multi-agent product discovery, recommendation, comparison, pricing, and cart assistance powered by a local Ollama-backed workflow.
            </p>
          </div>
          <div className="flex items-center gap-4">
            <div className="rounded-2xl bg-canvas px-5 py-4 text-sm text-slate-600">
              Signed in as <span className="font-semibold text-ink">{auth.user.full_name}</span>
            </div>
            <div className="flex rounded-xl border border-slate-200 overflow-hidden text-sm">
              {(["chat", "analytics"] as const).map(t => (
                <button
                  key={t}
                  onClick={() => setActiveTab(t)}
                  className={`px-4 py-2 capitalize transition-colors ${
                    activeTab === t
                      ? "bg-leaf text-white font-medium"
                      : "bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {t === "analytics" ? "📊 Analytics" : "💬 Chat"}
                </button>
              ))}
            </div>
          </div>
        </header>

        {activeTab === "chat" ? (
          <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
            <div className="space-y-6">
              <ChatPanel
                connected={connected}
                transport={transport}
                latestResponse={latestResponse}
                token={auth.token.access_token}
                onSend={(message) =>
                  sendMessage({
                    message,
                    language: "en",
                    context: {
                      current_page: "dashboard",
                      previous_query: latestResponse?.response_text ?? null,
                      cart_value: cart?.total_amount ?? 0,
                      intent_history: [latestResponse?.intent ?? "browse"],
                      comparison_ids: []
                    }
                  }, auth.user.customer_id)
                }
              />
              {personalization ? (
                <section className="rounded-3xl border border-white/60 bg-white/80 p-5 shadow-xl backdrop-blur">
                  <p className="text-sm uppercase tracking-[0.28em] text-leaf">Personalization</p>
                  <p className="mt-2 text-sm text-slate-600">
                    {personalization.total_events} learned interactions.
                    {personalization.preferred_categories.length
                      ? ` Preferred: ${personalization.preferred_categories.join(", ")}.`
                      : " Start browsing to train recommendations."}
                  </p>
                </section>
              ) : null}
              <ProductList
                products={catalog}
                onAddToCart={handleAddToCart}
                onCompare={handleCompare}
                onImageSearch={handleImageSearch}
                comparisonSummary={comparisonSummary}
                imageSearchSummary={imageSearchSummary}
              />
            </div>
            <CartPanel
              cart={cart}
              optimization={optimization}
              bundles={bundles}
              recovery={recovery}
              onAddOne={handleAddOneInCart}
              onRemoveItem={handleRemoveFromCart}
              onOptimize={handleOptimizeCart}
              onRecovery={handleRecovery}
            />
          </div>
        ) : (
          <AnalyticsDashboard token={auth.token.access_token} />
        )}
      </div>
    </main>
  );
}

export default App;
