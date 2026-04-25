from __future__ import annotations

import re
from typing import Any

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import AgentState
from app.core.config import settings
from app.db.models.customer import Customer
from app.schemas.cart import CartSummary
from app.schemas.chat import AgentResponse, SuggestedAction
from app.services.ab_testing_service import ab_testing_service
from app.services.behavior_service import behavior_service
from app.services.bundle_service import bundle_service
from app.services.cart_service import cart_service
from app.services.catalog_service import catalog_service
from app.services.conversation_service import conversation_log_service
from app.services.ollama_service import ollama_service
from app.services.pricing_service import pricing_service
from app.services.recommendation_service import recommendation_service
from app.services.redis_service import redis_service
from app.services.support_service import support_service
from app.services.vector_service import vector_service


class ShoppingWorkflow:
    _CATEGORY_SYNONYMS = {
        "smartphones": [
            "phone", "smartphone", "mobile", "android", "iphone", "camera phone", "5g phone",
        ],
        "laptops": [
            "laptop", "notebook", "ultrabook", "macbook", "gaming laptop", "office laptop",
        ],
        "audio": [
            "headphone", "headphones", "earbuds", "earphone", "speaker", "audio", "anc", "tws",
        ],
        "accessories": ["power bank", "charger", "charging", "usb cable", "accessory", "phone accessory"],
        "tablets": ["tablet", "ipad", "tab", "e reader"],
        "footwear": ["shoe", "shoes", "running shoe", "sneaker", "sandals", "slippers", "boots"],
        "fashion": [
            "fashion", "clothes", "clothing", "apparel", "tshirt", "shirt", "jeans", "kurta", "dress", "top",
        ],
        "home-kitchen": [
            "cookware", "mixer", "grinder", "kitchen", "utensil", "air fryer", "pan", "pressure cooker", "bottle",
        ],
        "appliances": [
            "refrigerator", "fridge", "washing machine", "washer", "ac", "air conditioner", "television", "tv",
        ],
        "beauty": ["face wash", "serum", "skincare", "makeup", "beauty", "foundation", "cleanser", "moisturizer"],
        "grocery": ["rice", "atta", "oil", "grocery", "snacks", "tea", "coffee", "daily essentials", "staples"],
        "books": ["book", "books", "novel", "self help", "study material", "read", "paperback"],
        "toys": ["toy", "toys", "lego", "kids game", "action figure", "gift for kids", "building set"],
        "watches": ["watch", "smartwatch", "fitness band", "analog watch", "wearable"],
        "bags": ["backpack", "bag", "luggage", "travel bag", "duffel", "sling bag", "trolley"],
    }

    _CATEGORY_HINTS = {
        "gift": ["toys", "beauty", "watches", "bags", "books"],
        "travel": ["bags", "home-kitchen", "audio", "accessories"],
        "fitness": ["footwear", "watches", "audio"],
        "office": ["laptops", "bags", "watches"],
        "student": ["laptops", "tablets", "bags", "books", "accessories"],
        "gaming": ["laptops", "smartphones", "audio"],
        "creator": ["laptops", "smartphones", "audio", "tablets", "accessories"],
        "kitchen": ["home-kitchen", "appliances"],
        "beauty": ["beauty"],
        "reading": ["books", "tablets"],
    }

    _BRANDS = [
        "samsung", "asus", "lenovo", "sony", "boat", "nike", "oneplus",
        "iqoo", "xiaomi", "realme", "poco", "motorola", "puma", "adidas",
        "lg", "ifb", "prestige", "milton", "maybelline", "loreal", "l'oreal",
        "titan", "fastrack", "american tourister", "wildcraft", "apple", "philips",
        "lego", "nerf", "hawkins", "mamaearth", "fortune", "tata", "aashirvaad",
        "fire-boltt", "levis", "biba", "jbl", "dell", "lakme", "nescafe", "classmate",
        "skybags", "cello",
    ]

    def __init__(self) -> None:
        graph = StateGraph(AgentState)
        graph.add_node("safety_agent", self.safety_node)
        graph.add_node("intent_agent", self.intent_node)
        graph.add_node("support_agent", self.support_node)
        graph.add_node("discovery_agent", self.discovery_node)
        graph.add_node("recommendation_agent", self.recommendation_node)
        graph.add_node("comparison_agent", self.comparison_node)
        graph.add_node("pricing_agent", self.pricing_node)
        graph.add_node("cart_agent", self.cart_node)
        graph.add_node("response_agent", self.response_node)
        graph.add_edge(START, "safety_agent")
        graph.add_conditional_edges(
            "safety_agent",
            self.route_after_safety,
            {"intent_agent": "intent_agent", "response_agent": "response_agent"},
        )
        graph.add_conditional_edges(
            "intent_agent",
            self.route_after_intent,
            {"support_agent": "support_agent", "discovery_agent": "discovery_agent"},
        )
        graph.add_edge("support_agent", "response_agent")
        graph.add_edge("discovery_agent", "recommendation_agent")
        graph.add_conditional_edges(
            "recommendation_agent",
            self.route_after_recommendation,
            {"comparison_agent": "comparison_agent", "pricing_agent": "pricing_agent"},
        )
        graph.add_edge("comparison_agent", "pricing_agent")
        graph.add_edge("pricing_agent", "cart_agent")
        graph.add_edge("cart_agent", "response_agent")
        graph.add_edge("response_agent", END)
        self.graph = graph.compile()

    # ------------------------------------------------------------------ #
    # Static helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _detect_category(message: str) -> str | None:
        lowered = message.lower()
        for category, keywords in ShoppingWorkflow._CATEGORY_SYNONYMS.items():
            if any(keyword in lowered for keyword in keywords):
                return category
        return None

    @staticmethod
    def _detect_brand(message: str) -> str | None:
        lowered = message.lower()
        for brand in ShoppingWorkflow._BRANDS:
            if brand in lowered:
                if brand == "iqoo":
                    return "iQOO"
                if brand in {"loreal", "l'oreal"}:
                    return "L'Oreal"
                return brand.title()
        return None

    @staticmethod
    def _detect_support_intent(message: str) -> bool:
        lowered = message.lower()
        return any(
            k in lowered
            for k in [
                "track", "return", "exchange", "refund", "order status", "cancel order",
                "delivery issue", "damaged", "replacement", "help with order",
            ]
        )

    @staticmethod
    def _detect_compare(message: str, context: dict[str, Any]) -> bool:
        lowered = message.lower()
        return "compare" in lowered or "vs" in lowered or len(context.get("comparison_ids", [])) >= 2

    @staticmethod
    def _detect_add_to_cart(message: str) -> bool:
        lowered = message.lower()
        return "add to cart" in lowered or lowered.startswith("add ")

    @staticmethod
    def _is_exploration_request(message: str) -> bool:
        lowered = message.lower()
        return any(
            phrase in lowered
            for phrase in [
                "show me", "browse", "explore", "what do you have", "anything good",
                "gift", "ideas", "recommend", "suggest", "looking for", "help me choose",
            ]
        )

    @staticmethod
    def _extract_use_case(message: str) -> str | None:
        lowered = message.lower()
        for use_case in ShoppingWorkflow._CATEGORY_HINTS:
            if use_case in lowered:
                return use_case
        return None

    @staticmethod
    def _extract_query_terms(message: str) -> list[str]:
        cleaned = re.sub(r"[^a-z0-9\s]", " ", message.lower())
        stop_terms = {
            "a", "an", "and", "the", "for", "with", "under", "below", "show", "need", "want",
            "please", "something", "some", "good", "best", "me", "my", "to", "of", "in", "on",
        }
        terms = []
        for token in cleaned.split():
            if len(token) >= 3 and token not in stop_terms:
                terms.append(token)
        return terms[:10]

    _CATEGORY_LABEL_MAP = {
        "smartphones": "Smartphones", "laptops": "Laptops", "audio": "Audio",
        "accessories": "Accessories",
        "tablets": "Tablets",
        "footwear": "Footwear", "fashion": "Fashion", "home-kitchen": "Home & Kitchen",
        "appliances": "Appliances", "beauty": "Beauty", "grocery": "Grocery",
        "books": "Books", "toys": "Toys", "watches": "Watches", "bags": "Bags & Luggage",
    }

    @staticmethod
    def _build_fallback_response_text(
        message: str,
        products: list[dict[str, Any]],
        comparison: str | None = None,
    ) -> str:
        if not products:
            return (
                "I could not generate a model-written reply right now, but I am ready to help. "
                "Try asking for a category, brand, or budget and I will show matching products."
            )

        lead = products[0]
        lines = [
            f"Here are some relevant options for '{message}'.",
            (
                f"Top pick: {lead['name']} by {lead['brand']} at Rs. {lead.get('discounted_price', lead.get('price', 0)):.0f}. "
                f"Why it fits: {lead.get('reasoning', 'strong overall match')}."
            ),
        ]
        if len(products) > 1:
            alternatives = ", ".join(
                f"{product['name']} (Rs. {product.get('discounted_price', product.get('price', 0)):.0f})"
                for product in products[1:3]
            )
            lines.append(f"Other good options: {alternatives}.")
        if comparison and "need at least two products" not in comparison.lower():
            lines.append(comparison)
        return " ".join(lines)

    # ------------------------------------------------------------------ #
    # Agent nodes
    # ------------------------------------------------------------------ #

    async def safety_node(self, state: AgentState) -> AgentState:
        lowered = state["message"].lower()
        blocked_terms = ["hack account", "stolen card", "fraud"]
        if any(term in lowered for term in blocked_terms):
            return {**state, "safe": False, "safety_reason": "The request violates shopping platform safety rules."}
        return {**state, "safe": True}

    async def intent_node(self, state: AgentState) -> AgentState:
        message = state["message"]
        context = state.get("context", {})

        # load cross-session memory preferences
        session_memory = await redis_service.get_conversation_memory(state["customer_id"], last_n=5)
        inferred_prefs = await redis_service.get_preferences(state["customer_id"])

        intent: dict[str, Any] = {
            "intent": "support" if self._detect_support_intent(message) else "shopping",
            "category": self._detect_category(message),
            "brand": self._detect_brand(message),
            "budget": ollama_service.extract_budget(message),
            "message": message,
            "compare_requested": self._detect_compare(message, context),
            "cart_action": "add" if self._detect_add_to_cart(message) else None,
            "emi_required": "emi" in message.lower(),
            "urgency": "high" if "today" in message.lower() or "urgent" in message.lower() else "normal",
            "explore_mode": self._is_exploration_request(message),
            "use_case": self._extract_use_case(message),
            "query_terms": self._extract_query_terms(message),
            "session_memory": session_memory,
            "inferred_preferences": inferred_prefs,
        }

        # infer preferred category from memory if not detected
        if not intent["category"] and inferred_prefs:
            best_cat = max(
                {k.replace("cat_score:", ""): int(v) for k, v in inferred_prefs.items() if k.startswith("cat_score:")}.items(),
                key=lambda x: x[1],
                default=(None, 0),
            )
            if best_cat[0]:
                intent["preferred_category_hint"] = best_cat[0]

        return {**state, "intent": intent}

    async def support_node(self, state: AgentState) -> AgentState:
        return {**state, "support_response": support_service.build_support_response(state["message"])}

    async def discovery_node(self, state: AgentState) -> AgentState:
        session: AsyncSession = state["context"]["db_session"]
        query = state["message"]
        intent = state["intent"]
        vector_results = vector_service.search(query, top_k=max(settings.vector_top_k * 4, 20))

        candidates = vector_results
        if intent.get("brand"):
            candidates = [c for c in candidates if c["brand"].lower() == intent["brand"].lower()] or candidates
        if intent.get("budget"):
            candidates = [c for c in candidates if c["price"] <= intent["budget"]]

        hinted_categories = []
        if intent.get("category"):
            hinted_categories.append(intent["category"])
        if intent.get("use_case"):
            hinted_categories.extend(self._CATEGORY_HINTS.get(intent["use_case"], []))
        if intent.get("preferred_category_hint"):
            hinted_categories.append(intent["preferred_category_hint"])

        if len(candidates) < 6 or intent.get("explore_mode"):
            category_hint = None
            for raw_hint in hinted_categories:
                category_hint = self._CATEGORY_LABEL_MAP.get(raw_hint or "", raw_hint)
                if category_hint:
                    break
            fallback_products = await catalog_service.list_products(
                session=session,
                query=query,
                category=category_hint,
                brand=intent.get("brand"),
                budget=intent.get("budget"),
                limit=max(settings.vector_top_k * 3, 20),
            )
            existing_ids = {c["product_id"] for c in candidates}
            for product in fallback_products:
                serialized = catalog_service.serialize_product(product)
                if serialized["product_id"] not in existing_ids:
                    candidates.append(serialized)
                    existing_ids.add(serialized["product_id"])

        if len(candidates) < 6 and hinted_categories:
            existing_ids = {c["product_id"] for c in candidates}
            for raw_hint in hinted_categories:
                category_hint = self._CATEGORY_LABEL_MAP.get(raw_hint or "", raw_hint)
                if not category_hint:
                    continue
                extra_products = await catalog_service.list_products(
                    session=session,
                    category=category_hint,
                    brand=intent.get("brand"),
                    budget=intent.get("budget"),
                    limit=10,
                )
                for product in extra_products:
                    serialized = catalog_service.serialize_product(product)
                    if serialized["product_id"] not in existing_ids:
                        candidates.append(serialized)
                        existing_ids.add(serialized["product_id"])

        if not candidates:
            broad_products = await catalog_service.list_products(
                session=session,
                budget=intent.get("budget"),
                limit=12,
            )
            candidates = [catalog_service.serialize_product(product) for product in broad_products]

        # record behavior event (fire-and-forget)
        try:
            await behavior_service.record_event(
                customer_id=state["customer_id"],
                event_type="search",
                category=intent.get("category"),
                query=query,
            )
        except Exception:
            pass

        return {**state, "candidates": candidates}

    async def recommendation_node(self, state: AgentState) -> AgentState:
        session: AsyncSession = state["context"]["db_session"]
        result = await session.execute(select(Customer).where(Customer.customer_id == state["customer_id"]))
        customer = result.scalar_one()
        recommendations = await recommendation_service.rank_products(
            session=session,
            customer=customer,
            candidates=state.get("candidates", []),
            intent=state["intent"],
        )
        return {**state, "recommendations": recommendations}

    async def comparison_node(self, state: AgentState) -> AgentState:
        """Multi-dimensional intelligent comparison."""
        recommendations = state.get("recommendations", [])[:5]
        if len(recommendations) < 2:
            return {**state, "comparison": {"summary": "I need at least two products to compare."}}

        left, right = recommendations[0], recommendations[1]

        def _attr_val(p: dict, key: str, default: Any = 0) -> Any:
            attrs = p.get("attributes") or {}
            return attrs.get(key, p.get(key, default))

        dims: list[str] = []

        # Price
        lp = left.get("discounted_price") or left.get("price", 0)
        rp = right.get("discounted_price") or right.get("price", 0)
        cheaper = left["name"] if lp <= rp else right["name"]
        dims.append(f"Price: {cheaper} is cheaper (Rs. {min(lp, rp):,.0f} vs Rs. {max(lp, rp):,.0f})")

        # Rating
        lr, rr = left.get("rating", 0), right.get("rating", 0)
        better_rated = left["name"] if lr >= rr else right["name"]
        dims.append(f"Rating: {better_rated} rated higher ({max(lr, rr)} stars)")

        # Delivery
        ld = left.get("delivery_time_days", 99)
        rd = right.get("delivery_time_days", 99)
        faster = left["name"] if ld <= rd else right["name"]
        dims.append(f"Delivery: {faster} arrives faster ({min(ld, rd)} days)")

        # EMI
        emi_products = [p["name"] for p in [left, right] if p.get("emi_available")]
        if emi_products:
            dims.append(f"EMI available on: {', '.join(emi_products)}")

        # Return policy
        lr_days = left.get("return_policy_days", 0)
        rr_days = right.get("return_policy_days", 0)
        better_return = left["name"] if lr_days >= rr_days else right["name"]
        dims.append(f"Return policy: {better_return} offers more ({max(lr_days, rr_days)} days)")

        # Verdict
        score_l = left.get("match_score", 0)
        score_r = right.get("match_score", 0)
        winner = left if score_l >= score_r else right
        summary = (
            f"**{left['name']}** vs **{right['name']}**: "
            + " | ".join(dims)
            + f" | Overall pick: **{winner['name']}**"
        )

        return {**state, "comparison": {"summary": summary, "dimensions": dims, "winner": winner["name"]}}

    async def pricing_node(self, state: AgentState) -> AgentState:
        customer_id = state["customer_id"]
        product_ids = [p["product_id"] for p in state.get("recommendations", [])]

        # pull live demand from Redis
        demand_data = {}
        try:
            demand_data = await redis_service.get_demand_data(product_ids)
        except Exception:
            pass

        # A/B variant
        ab_variant = "control"
        try:
            ab_variant = ab_testing_service.assign_variant(customer_id, "pricing_strategy")
        except Exception:
            pass

        priced = pricing_service.apply_dynamic_pricing(
            products=state.get("recommendations", []),
            intent=state["intent"],
            demand_data=demand_data,
            ab_variant=ab_variant,
        )

        # flash sale pass
        final = []
        for p in priced:
            if pricing_service.is_flash_sale_active(p["product_id"]):
                p = pricing_service.compute_flash_price(p)
            final.append(p)

        return {**state, "pricing": final}

    async def cart_node(self, state: AgentState) -> AgentState:
        session: AsyncSession = state["context"]["db_session"]
        pricing = state.get("pricing", [])
        cart_summary: CartSummary | None = None

        if state["intent"].get("cart_action") == "add" and pricing:
            cart_summary = await cart_service.add_to_cart(
                session=session,
                customer_id=state["customer_id"],
                product_id=pricing[0]["product_id"],
                quantity=1,
            )
            # record purchase-intent event
            try:
                await behavior_service.record_event(
                    customer_id=state["customer_id"],
                    event_type="add_to_cart",
                    product_id=pricing[0]["product_id"],
                    category=pricing[0].get("category"),
                )
                await redis_service.mark_cart_activity(state["customer_id"])
            except Exception:
                pass
        else:
            cart_summary = await cart_service.get_cart_summary(session=session, customer_id=state["customer_id"])

        # bundle suggestions
        bundles: list[dict] = []
        try:
            cart_items = cart_summary.model_dump().get("items", []) if cart_summary else []
            bundles = bundle_service.get_bundle_suggestions(
                cart_items=cart_items,
                catalog=pricing,
                max_bundles=2,
            )
        except Exception:
            pass

        return {**state, "cart": cart_summary.model_dump(), "bundles": bundles}

    async def response_node(self, state: AgentState) -> AgentState:
        if not state.get("safe", True):
            payload = AgentResponse(
                response_text=state["safety_reason"],
                intent="blocked",
                products=[],
                suggested_actions=[],
                follow_up_questions=[],
                cart=None,
                agent_confidence=0.99,
                metadata={"safe": False},
            )
            return {**state, "response_payload": payload.model_dump()}

        intent_name = state["intent"]["intent"] if state.get("intent") else "shopping"
        if intent_name == "support":
            text = state.get("support_response", "How can I help with your order today?")
            payload = AgentResponse(
                response_text=text,
                intent="support",
                products=[],
                suggested_actions=[SuggestedAction(type="support", label="Share Order ID")],
                follow_up_questions=["Would you like help with tracking, returns, or refunds?"],
                cart=CartSummary(**state["cart"]) if state.get("cart") else None,
                agent_confidence=0.91,
                metadata={"source": "support"},
            )
            return {**state, "response_payload": payload.model_dump()}

        priced_products = state.get("pricing", [])
        comparison = state.get("comparison", {}).get("summary")
        bundles = state.get("bundles", [])

        prompt_context = {
            "intent": state["intent"],
            "recommended_products": priced_products,
            "comparison_summary": comparison,
            "cart": state.get("cart"),
            "session_memory": state["intent"].get("session_memory", []),
            "bundles": bundles,
        }
        try:
            response_text = await ollama_service.build_assistant_response(state["message"], prompt_context)
        except Exception:
            response_text = self._build_fallback_response_text(
                state["message"],
                priced_products,
                comparison=comparison,
            )

        follow_ups = ["Would you like me to compare these options side by side?"]
        if intent_name == "shopping" and not priced_products:
            follow_ups = [
                "Do you want options in a specific category or budget?",
                "Should I show popular picks across electronics, fashion, home, or grocery?",
            ]
        if any(p["emi_available"] for p in priced_products):
            follow_ups.append("Do you want EMI-friendly options only?")
        if bundles:
            follow_ups.append("Would you like to see bundle deals for even more savings?")

        payload = AgentResponse(
            response_text=response_text,
            intent="shopping",
            products=[
                {
                    "product_id": p["product_id"],
                    "name": p["name"],
                    "brand": p["brand"],
                    "category": p["category"],
                    "price": p["price"],
                    "discounted_price": p["discounted_price"],
                    "match_score": p["match_score"],
                    "reasoning": p["reasoning"],
                    "attributes": p["attributes"],
                    "emi_available": p["emi_available"],
                    "stock_quantity": p["stock_quantity"],
                    "dynamic_discount_percent": p.get("dynamic_discount_percent", 0),
                    "price_tag": p.get("price_tag", ""),
                    "ab_variant": p.get("ab_variant", "control"),
                    "rating": p.get("rating", 0),
                    "delivery_time_days": p.get("delivery_time_days", 0),
                    "return_policy_days": p.get("return_policy_days", 0),
                }
                for p in priced_products
            ],
            suggested_actions=[
                SuggestedAction(
                    type="add_to_cart",
                    label="Add best match to cart",
                    payload={"product_id": priced_products[0]["product_id"]},
                )
                if priced_products
                else SuggestedAction(type="browse", label="Browse all products")
            ],
            follow_up_questions=follow_ups,
            cart=CartSummary(**state["cart"]) if state.get("cart") else None,
            agent_confidence=0.9,
            metadata={
                "comparison": comparison,
                "safe": True,
                "bundles": bundles,
                "ab_variant": priced_products[0].get("ab_variant", "control") if priced_products else "control",
            },
        )

        if state["session_id"]:
            try:
                await redis_service.set_session_context(state["session_id"], payload.model_dump_json())
                # persist cross-session memory
                await redis_service.append_conversation_turn(
                    customer_id=state["customer_id"],
                    role="user",
                    content=state["message"],
                )
                await redis_service.append_conversation_turn(
                    customer_id=state["customer_id"],
                    role="assistant",
                    content=payload.response_text,
                    extra={"intent": payload.intent},
                )
                # update inferred category preference
                if state["intent"].get("category"):
                    await redis_service.update_preference(
                        state["customer_id"],
                        f"cat_score:{state['intent']['category']}",
                        "1",
                    )
            except Exception:
                pass
            await conversation_log_service.write_log(
                session_id=state["session_id"],
                customer_id=state["customer_id"],
                user_message=state["message"],
                assistant_message=payload.response_text,
                intent=payload.intent,
                product_ids=[p["product_id"] for p in priced_products],
            )

        return {**state, "response_payload": payload.model_dump()}

    # ------------------------------------------------------------------ #
    # Routing
    # ------------------------------------------------------------------ #

    @staticmethod
    def route_after_safety(state: AgentState) -> str:
        return "intent_agent" if state.get("safe", True) else "response_agent"

    @staticmethod
    def route_after_intent(state: AgentState) -> str:
        return "support_agent" if state["intent"]["intent"] == "support" else "discovery_agent"

    @staticmethod
    def route_after_recommendation(state: AgentState) -> str:
        return "comparison_agent" if state["intent"].get("compare_requested") else "pricing_agent"

    # ------------------------------------------------------------------ #
    # Entry point
    # ------------------------------------------------------------------ #

    async def run(
        self,
        session: AsyncSession,
        session_id: str,
        customer_id: str,
        message: str,
        language: str,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        state = AgentState(
            session_id=session_id,
            customer_id=customer_id,
            message=message,
            language=language,
            context={**context, "db_session": session},
        )
        result = await self.graph.ainvoke(state)
        return result["response_payload"]


shopping_workflow = ShoppingWorkflow()
