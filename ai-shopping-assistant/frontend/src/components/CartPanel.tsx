import { CartSummary } from "../lib/api";

type CartPanelProps = {
  cart: CartSummary | null;
  optimization: { suggestions: string[]; total: number } | null;
  bundles: Array<{ bundle_id: string; bundle_price: number; savings: number; reason: string }>;
  recovery: { abandoned: boolean; recovery_discount_pct: number; message: string } | null;
  onAddOne: (productId: string) => void;
  onRemoveItem: (cartItemId: number) => void;
  onOptimize: () => void;
  onRecovery: () => void;
};

export function CartPanel({ cart, optimization, bundles, recovery, onAddOne, onRemoveItem, onOptimize, onRecovery }: CartPanelProps) {
  return (
    <aside className="rounded-3xl border border-white/60 bg-white/80 p-6 shadow-xl backdrop-blur">
      <p className="text-sm uppercase tracking-[0.28em] text-leaf">Cart</p>
      <h2 className="mt-2 font-display text-3xl text-ink">Current basket</h2>
      <div className="mt-5 space-y-4">
        {cart?.items.length ? (
          cart.items.map((item) => (
            <div key={item.cart_item_id} className="rounded-2xl bg-canvas p-4">
              <p className="font-medium text-ink">{item.name}</p>
              <p className="mt-1 text-sm text-slate-600">
                Qty {item.quantity} · Rs. {item.subtotal}
              </p>
              <div className="mt-3 flex gap-2">
                <button
                  className="rounded-lg bg-ink px-3 py-1 text-xs font-medium text-white hover:bg-slate-800"
                  onClick={() => onAddOne(item.product_id)}
                >
                  +1
                </button>
                <button
                  className="rounded-lg bg-red-100 px-3 py-1 text-xs font-medium text-red-700 hover:bg-red-200"
                  onClick={() => onRemoveItem(item.cart_item_id)}
                >
                  Remove
                </button>
              </div>
            </div>
          ))
        ) : (
          <p className="rounded-2xl bg-canvas p-4 text-sm text-slate-600">Your cart is empty.</p>
        )}
      </div>
      <div className="mt-6 rounded-2xl bg-ink p-4 text-white">
        <p className="text-sm text-slate-300">Total</p>
        <p className="mt-1 text-2xl font-semibold">Rs. {cart?.total_amount ?? 0}</p>
      </div>
      <div className="mt-4 grid gap-2">
        <button className="rounded-xl bg-leaf px-4 py-2 text-sm font-medium text-white" onClick={onOptimize}>
          Optimize cart
        </button>
        <button className="rounded-xl bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm" onClick={onRecovery}>
          Check recovery offer
        </button>
      </div>
      {optimization?.suggestions.length ? (
        <div className="mt-4 rounded-2xl bg-canvas p-4">
          <p className="text-sm font-semibold text-ink">Optimization</p>
          <div className="mt-2 space-y-2">
            {optimization.suggestions.map((item) => (
              <p key={item} className="text-xs text-slate-600">{item}</p>
            ))}
          </div>
        </div>
      ) : null}
      {bundles.length ? (
        <div className="mt-4 rounded-2xl bg-canvas p-4">
          <p className="text-sm font-semibold text-ink">Bundle recommendations</p>
          <div className="mt-2 space-y-2">
            {bundles.map((bundle) => (
              <p key={bundle.bundle_id} className="text-xs text-slate-600">
                {bundle.reason} Save Rs. {bundle.savings}; bundle price Rs. {bundle.bundle_price}.
              </p>
            ))}
          </div>
        </div>
      ) : null}
      {recovery ? (
        <p className="mt-4 rounded-2xl bg-ember/10 p-4 text-xs text-ember">{recovery.message}</p>
      ) : null}
    </aside>
  );
}
