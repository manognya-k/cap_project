import { ProductRecommendation } from "../lib/api";

type ProductListProps = {
  products: ProductRecommendation[];
  onAddToCart: (productId: string) => void;
  onCompare: (productIds: string[]) => void;
  onImageSearch: (file: File) => void;
  comparisonSummary: string | null;
  imageSearchSummary: string | null;
};

export function ProductList({ products, onAddToCart, onCompare, onImageSearch, comparisonSummary, imageSearchSummary }: ProductListProps) {
  const compareIds = products.slice(0, 3).map((product) => product.product_id);

  return (
    <section className="rounded-3xl border border-white/60 bg-white/80 p-6 shadow-xl backdrop-blur">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-sm uppercase tracking-[0.28em] text-ember">Recommendations</p>
          <h2 className="mt-2 font-display text-3xl text-ink">Suggested products</h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            className="rounded-xl bg-ink px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
            disabled={compareIds.length < 2}
            onClick={() => onCompare(compareIds)}
          >
            Compare top picks
          </button>
          <label className="cursor-pointer rounded-xl bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm hover:text-ink">
            Find similar image
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) onImageSearch(file);
                event.currentTarget.value = "";
              }}
            />
          </label>
          <span className="rounded-full bg-canvas px-3 py-1 text-sm text-slate-600">{products.length} items</span>
        </div>
      </div>
      {comparisonSummary ? (
        <p className="mt-4 rounded-2xl bg-slate-900 px-4 py-3 text-sm text-white">{comparisonSummary}</p>
      ) : null}
      {imageSearchSummary ? (
        <p className="mt-3 rounded-2xl bg-leaf/10 px-4 py-3 text-sm text-leaf">{imageSearchSummary}</p>
      ) : null}
      <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {products.map((product) => (
          <article key={product.product_id} className="rounded-2xl border border-slate-100 bg-canvas p-5 shadow-sm">
            <p className="text-xs uppercase tracking-[0.2em] text-slate-500">{product.category}</p>
            <h3 className="mt-2 text-lg font-semibold text-ink">{product.name}</h3>
            <p className="mt-1 text-sm text-slate-600">{product.brand}</p>
            <div className="mt-4 flex items-end gap-3">
              <span className="text-2xl font-semibold text-ink">Rs. {product.discounted_price}</span>
              <span className="text-sm text-slate-400 line-through">Rs. {product.price}</span>
            </div>
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              {product.price_tag ? <span className="rounded-full bg-white px-2 py-1 text-leaf">{product.price_tag}</span> : null}
              {product.dynamic_discount_percent ? <span className="rounded-full bg-white px-2 py-1 text-slate-600">{product.dynamic_discount_percent}% dynamic off</span> : null}
              {product.image_match_score ? <span className="rounded-full bg-white px-2 py-1 text-ember">Image match {product.image_match_score}</span> : null}
            </div>
            <p className="mt-3 text-sm text-slate-600">{product.reasoning}</p>
            <p className="mt-2 text-xs text-leaf">Match score: {(product.match_score * 100).toFixed(0)}%</p>
            <button
              className="mt-4 rounded-xl bg-ember px-4 py-2 text-sm font-medium text-white transition hover:bg-orange-600"
              onClick={() => onAddToCart(product.product_id)}
            >
              Add to cart
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
