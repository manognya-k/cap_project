import { useEffect, useState } from "react";
import { API_BASE_URL } from "../lib/api";

interface IntentCount { intent: string; count: number; }
interface DailyVolume { date: string; queries: number; }
interface ConversionFunnel { view: number; add_to_cart: number; purchase: number; conversion_rate_pct: number; }
interface InventorySummary { total_products: number; low_stock_products: number; out_of_stock_products: number; healthy_stock_products: number; }
interface CartStats { total_cart_items: number; active_carts: number; avg_items_per_cart: number; }
interface DashboardSnapshot {
  intent_distribution: IntentCount[];
  daily_query_volume: DailyVolume[];
  conversion_funnel: ConversionFunnel;
  inventory: InventorySummary;
  cart: CartStats;
}

interface InventoryAlert {
  product_id: string; name: string; current_stock: number;
  days_remaining: number; risk: string; reorder_qty: number;
}

interface Props { token: string; }

const RISK_COLOURS: Record<string, string> = {
  critical: "bg-red-100 text-red-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-yellow-100 text-yellow-800",
  low: "bg-green-100 text-green-800",
};

export function AnalyticsDashboard({ token }: Props) {
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [alerts, setAlerts] = useState<InventoryAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"overview" | "inventory" | "ab">("overview");

  useEffect(() => {
    const headers = { Authorization: `Bearer ${token}` };
    Promise.all([
      fetch(`${API_BASE_URL}/analytics/dashboard`, { headers }).then(r => r.json()),
      fetch(`${API_BASE_URL}/analytics/inventory/alerts`, { headers }).then(r => r.json()),
    ])
      .then(([snap, inv]) => {
        setSnapshot(snap);
        setAlerts(inv);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [token]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-48 text-slate-400">
        Loading analytics…
      </div>
    );
  }

  if (!snapshot) return null;

  const { intent_distribution, daily_query_volume, conversion_funnel, inventory, cart } = snapshot;
  const maxQueryVol = Math.max(...daily_query_volume.map(d => d.queries), 1);

  return (
    <div className="space-y-6">
      {/* Tab bar */}
      <div className="flex gap-2 border-b border-slate-200">
        {(["overview", "inventory", "ab"] as const).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg capitalize transition-colors ${
              tab === t
                ? "border-b-2 border-leaf text-leaf"
                : "text-slate-500 hover:text-slate-700"
            }`}
          >
            {t === "ab" ? "A/B Testing" : t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {/* KPI Cards */}
          <KpiCard title="Total Products" value={inventory.total_products} />
          <KpiCard title="Active Carts" value={cart.active_carts} />
          <KpiCard title="Avg Items/Cart" value={cart.avg_items_per_cart} />
          <KpiCard
            title="Conversion Rate"
            value={`${conversion_funnel.conversion_rate_pct}%`}
            highlight
          />

          {/* Intent Distribution */}
          <div className="md:col-span-2 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-700">Intent Distribution (7d)</h3>
            <div className="space-y-2">
              {intent_distribution.slice(0, 6).map(({ intent, count }) => {
                const total = intent_distribution.reduce((s, i) => s + i.count, 0);
                const pct = total > 0 ? Math.round((count / total) * 100) : 0;
                return (
                  <div key={intent} className="flex items-center gap-3 text-sm">
                    <span className="w-24 truncate text-slate-600 capitalize">{intent}</span>
                    <div className="flex-1 h-2 rounded bg-slate-100">
                      <div
                        className="h-2 rounded bg-leaf transition-all"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <span className="w-8 text-right text-xs text-slate-400">{pct}%</span>
                  </div>
                );
              })}
              {intent_distribution.length === 0 && (
                <p className="text-xs text-slate-400">No conversation data yet.</p>
              )}
            </div>
          </div>

          {/* Conversion Funnel */}
          <div className="md:col-span-2 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-700">Conversion Funnel (7d)</h3>
            <div className="space-y-3">
              {[
                { label: "Views", value: conversion_funnel.view, colour: "bg-blue-400" },
                { label: "Add to Cart", value: conversion_funnel.add_to_cart, colour: "bg-yellow-400" },
                { label: "Purchase", value: conversion_funnel.purchase, colour: "bg-green-500" },
              ].map(({ label, value, colour }) => {
                const maxFunnel = Math.max(conversion_funnel.view, 1);
                return (
                  <div key={label} className="flex items-center gap-3 text-sm">
                    <span className="w-24 text-slate-600">{label}</span>
                    <div className="flex-1 h-3 rounded bg-slate-100">
                      <div
                        className={`h-3 rounded ${colour} transition-all`}
                        style={{ width: `${Math.round((value / maxFunnel) * 100)}%` }}
                      />
                    </div>
                    <span className="w-10 text-right text-xs font-medium text-slate-700">{value}</span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Daily Query Volume – sparkline */}
          <div className="md:col-span-4 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-700">Daily Query Volume (14d)</h3>
            {daily_query_volume.length > 0 ? (
              <div className="flex items-end gap-1 h-20">
                {daily_query_volume.map(({ date, queries }) => (
                  <div
                    key={date}
                    title={`${date}: ${queries} queries`}
                    className="flex-1 bg-leaf/70 rounded-t hover:bg-leaf transition-colors cursor-default"
                    style={{ height: `${Math.max(4, Math.round((queries / maxQueryVol) * 80))}px` }}
                  />
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">No data yet.</p>
            )}
            <div className="mt-1 flex justify-between text-xs text-slate-400">
              <span>{daily_query_volume[0]?.date ?? ""}</span>
              <span>{daily_query_volume[daily_query_volume.length - 1]?.date ?? ""}</span>
            </div>
          </div>
        </div>
      )}

      {tab === "inventory" && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-4">
            <KpiCard title="Total Products" value={inventory.total_products} />
            <KpiCard title="Healthy Stock" value={inventory.healthy_stock_products} />
            <KpiCard title="Low Stock" value={inventory.low_stock_products} />
            <KpiCard title="Out of Stock" value={inventory.out_of_stock_products} />
          </div>

          <div className="rounded-2xl border border-slate-100 bg-white shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100">
              <h3 className="text-sm font-semibold text-slate-700">
                Low Stock Alerts ({alerts.length})
              </h3>
            </div>
            {alerts.length === 0 ? (
              <p className="px-5 py-4 text-sm text-slate-400">All products are well stocked.</p>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-50 text-left text-xs text-slate-500">
                    <th className="px-5 py-2">Product</th>
                    <th className="px-5 py-2 text-right">Stock</th>
                    <th className="px-5 py-2 text-right">Days Left</th>
                    <th className="px-5 py-2 text-right">Reorder Qty</th>
                    <th className="px-5 py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {alerts.map(a => (
                    <tr key={a.product_id} className="hover:bg-slate-50">
                      <td className="px-5 py-2 font-medium text-slate-700">{a.name}</td>
                      <td className="px-5 py-2 text-right text-slate-600">{a.current_stock}</td>
                      <td className="px-5 py-2 text-right text-slate-600">{a.days_remaining}</td>
                      <td className="px-5 py-2 text-right text-slate-600">{a.reorder_qty}</td>
                      <td className="px-5 py-2">
                        <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${RISK_COLOURS[a.risk] ?? ""}`}>
                          {a.risk}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === "ab" && (
        <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
          <h3 className="mb-1 text-sm font-semibold text-slate-700">A/B Experiment: pricing_strategy</h3>
          <p className="mb-4 text-xs text-slate-400">
            Variant assignment is deterministic per customer. Results update as conversions are recorded.
          </p>
          <ABExperimentPanel token={token} />
        </div>
      )}
    </div>
  );
}

// ---- sub-components ----

function KpiCard({ title, value, highlight = false }: { title: string; value: string | number; highlight?: boolean }) {
  return (
    <div className={`rounded-2xl border p-5 shadow-sm ${highlight ? "border-leaf/30 bg-leaf/5" : "border-slate-100 bg-white"}`}>
      <p className="text-xs text-slate-500">{title}</p>
      <p className={`mt-1 text-2xl font-bold ${highlight ? "text-leaf" : "text-ink"}`}>{value}</p>
    </div>
  );
}

function ABExperimentPanel({ token }: { token: string }) {
  const [data, setData] = useState<Record<string, { impressions: number; conversions: number; revenue: number }> | null>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/analytics/ab/pricing_strategy`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(r => r.json())
      .then(d => setData(d.variants))
      .catch(console.error);
  }, [token]);

  if (!data) return <p className="text-xs text-slate-400">Loading…</p>;

  const variants = Object.entries(data);
  if (variants.length === 0) return <p className="text-xs text-slate-400">No experiment data yet.</p>;

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="bg-slate-50 text-left text-xs text-slate-500">
          <th className="px-4 py-2">Variant</th>
          <th className="px-4 py-2 text-right">Impressions</th>
          <th className="px-4 py-2 text-right">Conversions</th>
          <th className="px-4 py-2 text-right">Revenue (₹)</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-50">
        {variants.map(([variant, stats]) => (
          <tr key={variant} className="hover:bg-slate-50">
            <td className="px-4 py-2 font-medium capitalize text-slate-700">{variant}</td>
            <td className="px-4 py-2 text-right text-slate-600">{stats.impressions}</td>
            <td className="px-4 py-2 text-right text-slate-600">{stats.conversions}</td>
            <td className="px-4 py-2 text-right text-slate-600">₹{stats.revenue?.toFixed(0) ?? 0}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
