"""Bundle recommendations and cart optimisation service.

Bundles are defined via static affinity rules (category pairs that commonly
co-occur) plus a dynamic pass that looks at items already in the cart.
"""
from __future__ import annotations

from typing import Any

# Category affinity map: if product A is in category X, suggest category Y
_CATEGORY_AFFINITY: dict[str, list[str]] = {
    "Smartphones": ["Audio", "Bags & Luggage", "Watches"],
    "Laptops": ["Bags & Luggage", "Audio"],
    "Audio": ["Smartphones", "Laptops"],
    "Footwear": ["Fashion", "Watches"],
    "Fashion": ["Footwear", "Bags & Luggage", "Watches"],
    "Home & Kitchen": ["Appliances", "Grocery"],
    "Appliances": ["Home & Kitchen"],
    "Beauty": ["Fashion"],
    "Books": ["Toys"],
    "Toys": ["Books"],
    "Watches": ["Fashion", "Footwear"],
    "Bags & Luggage": ["Laptops", "Fashion"],
    "Grocery": ["Home & Kitchen"],
}

# Bundle discount: save X% when buying both
_BUNDLE_DISCOUNT = 5.0


class BundleService:
    def get_bundle_suggestions(
        self,
        cart_items: list[dict[str, Any]],
        catalog: list[dict[str, Any]],
        max_bundles: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Given current cart items and a product catalog, return bundle offers.

        Returns a list of bundle dicts:
          {
            "bundle_id": str,
            "products": [product_dict, ...],
            "combined_price": float,
            "bundle_price": float,
            "savings": float,
            "reason": str,
          }
        """
        cart_categories = {item.get("category", "") for item in cart_items}
        cart_ids = {item.get("product_id", "") for item in cart_items}
        bundles: list[dict[str, Any]] = []

        for cat in cart_categories:
            suggested_cats = _CATEGORY_AFFINITY.get(cat, [])
            for scat in suggested_cats:
                # find the top-rated product in the suggested category not already in cart
                candidates = [
                    p for p in catalog
                    if p.get("category") == scat and p.get("product_id") not in cart_ids
                ]
                if not candidates:
                    continue
                best = max(candidates, key=lambda p: p.get("rating", 0))

                # pair it with the cheapest item in the triggering category from cart
                trigger = next(
                    (item for item in cart_items if item.get("category") == cat), None
                )
                if trigger is None:
                    continue

                combined = round(
                    (trigger.get("discounted_price") or trigger.get("price", 0))
                    + best.get("price", 0),
                    2,
                )
                bundle_price = round(combined * (1 - _BUNDLE_DISCOUNT / 100), 2)
                savings = round(combined - bundle_price, 2)

                bundles.append(
                    {
                        "bundle_id": f"{trigger['product_id']}+{best['product_id']}",
                        "products": [trigger, best],
                        "combined_price": combined,
                        "bundle_price": bundle_price,
                        "bundle_discount_pct": _BUNDLE_DISCOUNT,
                        "savings": savings,
                        "reason": f"Customers who bought {trigger.get('name', cat)} also love {best.get('name', scat)}",
                    }
                )
                if len(bundles) >= max_bundles:
                    return bundles

        return bundles

    def optimize_cart(
        self,
        cart_items: list[dict[str, Any]],
        budget: float | None = None,
    ) -> dict[str, Any]:
        """
        Suggest cart optimisations:
          - remove lowest-rated item if over budget
          - flag items with low stock
          - highlight best-value item
        """
        if not cart_items:
            return {"suggestions": [], "total": 0.0}

        total = sum(
            (item.get("discounted_price") or item.get("price", 0)) * item.get("quantity", 1)
            for item in cart_items
        )

        suggestions: list[str] = []

        if budget and total > budget:
            cheapest_removable = min(
                cart_items,
                key=lambda i: (i.get("discounted_price") or i.get("price", 0)),
            )
            suggestions.append(
                f"Remove '{cheapest_removable.get('name', 'item')}' to stay within your ₹{budget:,.0f} budget."
            )

        low_stock = [i for i in cart_items if i.get("stock_quantity", 99) < 10]
        for item in low_stock:
            suggestions.append(
                f"⚠️ Only {item['stock_quantity']} left of '{item.get('name', '')}' — order soon!"
            )

        best_value = max(
            cart_items,
            key=lambda i: (i.get("rating", 0) / max(i.get("discounted_price") or i.get("price", 1), 1)),
        )
        suggestions.append(
            f"Best value in your cart: '{best_value.get('name', '')}' ⭐ {best_value.get('rating', 'N/A')}"
        )

        return {"suggestions": suggestions, "total": round(total, 2)}


bundle_service = BundleService()
