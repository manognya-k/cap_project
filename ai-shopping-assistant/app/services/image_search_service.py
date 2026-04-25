"""Multi-modal image search service.

Accepts an uploaded image, extracts dominant colour palette and texture
descriptors (no heavy ML model required), then matches against products using
category/colour keyword affinity.  If CLIP (transformers) is available it uses
real embedding similarity instead.
"""
from __future__ import annotations

import io
import math
from typing import Any


_COLOUR_TO_CATEGORY: dict[str, list[str]] = {
    "red": ["Fashion", "Beauty", "Footwear"],
    "blue": ["Fashion", "Electronics", "Smartphones", "Laptops"],
    "black": ["Audio", "Laptops", "Watches", "Bags & Luggage"],
    "white": ["Home & Kitchen", "Appliances", "Audio"],
    "green": ["Grocery", "Home & Kitchen", "Fashion"],
    "yellow": ["Grocery", "Toys", "Fashion"],
    "brown": ["Bags & Luggage", "Books", "Footwear"],
    "gray": ["Appliances", "Laptops", "Audio"],
    "pink": ["Beauty", "Fashion"],
    "orange": ["Grocery", "Toys", "Fashion"],
}


class ImageSearchService:
    def __init__(self) -> None:
        self._clip_model = None
        self._clip_processor = None
        self._use_clip = False

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def search_by_image(
        self,
        image_bytes: bytes,
        catalog: list[dict[str, Any]],
        top_k: int = 6,
    ) -> list[dict[str, Any]]:
        """
        Find products visually similar to the uploaded image.

        Falls back to colour-histogram matching when CLIP is unavailable.
        """
        if self._try_load_clip():
            return self._clip_search(image_bytes, catalog, top_k)
        return self._colour_search(image_bytes, catalog, top_k)

    def extract_image_features(self, image_bytes: bytes) -> dict[str, Any]:
        """Return human-readable image features (colours, brightness, etc.)."""
        dominant_colours = self._get_dominant_colours(image_bytes)
        brightness = self._get_brightness(image_bytes)
        return {
            "dominant_colours": dominant_colours,
            "brightness": brightness,
            "suggested_categories": self._infer_categories(dominant_colours),
        }

    # ------------------------------------------------------------------ #
    # Colour histogram matching (CPU-only fallback)
    # ------------------------------------------------------------------ #

    def _colour_search(
        self,
        image_bytes: bytes,
        catalog: list[dict[str, Any]],
        top_k: int,
    ) -> list[dict[str, Any]]:
        dominant_colours = self._get_dominant_colours(image_bytes)
        suggested_cats = self._infer_categories(dominant_colours)

        scored: list[tuple[float, dict[str, Any]]] = []
        for product in catalog:
            score = 0.0
            cat = product.get("category", "")
            if cat in suggested_cats:
                score += 3.0
            # keyword overlap with colour names
            description = (product.get("description") or "") + " ".join(
                product.get("keywords") or []
            )
            description_lower = description.lower()
            for colour in dominant_colours:
                if colour in description_lower:
                    score += 1.0
            score += product.get("rating", 0) * 0.2
            scored.append((score, product))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {**p, "image_match_score": round(s, 2)}
            for s, p in scored[:top_k]
            if s > 0
        ]

    # ------------------------------------------------------------------ #
    # CLIP-based matching (optional, requires transformers + torch)
    # ------------------------------------------------------------------ #

    def _try_load_clip(self) -> bool:
        if self._use_clip:
            return True
        try:
            from transformers import CLIPModel, CLIPProcessor  # type: ignore[import]
            import torch  # type: ignore[import]

            self._clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            self._clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            self._clip_model.eval()
            self._use_clip = True
            return True
        except Exception:
            return False

    def _clip_search(
        self, image_bytes: bytes, catalog: list[dict[str, Any]], top_k: int
    ) -> list[dict[str, Any]]:
        from PIL import Image  # type: ignore[import]
        import torch  # type: ignore[import]

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        texts = [
            f"{p.get('name', '')} {p.get('category', '')} {p.get('description', '')}"[:77]
            for p in catalog
        ]
        inputs = self._clip_processor(  # type: ignore[misc]
            text=texts, images=[image] * len(texts), return_tensors="pt", padding=True, truncation=True
        )
        with torch.no_grad():
            outputs = self._clip_model(**inputs)  # type: ignore[misc]
            logits = outputs.logits_per_image[0]
            probs = logits.softmax(dim=0).tolist()

        scored = sorted(zip(probs, catalog), key=lambda x: x[0], reverse=True)
        return [
            {**p, "image_match_score": round(float(s), 4)}
            for s, p in scored[:top_k]
        ]

    # ------------------------------------------------------------------ #
    # Image analysis helpers (Pillow-based)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _get_dominant_colours(image_bytes: bytes, n_colours: int = 3) -> list[str]:
        try:
            from PIL import Image  # type: ignore[import]
        except ImportError:
            return ["unknown"]

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img = img.resize((50, 50))
        pixels = list(img.getdata())

        # Bucket pixels into named colours
        colour_buckets: dict[str, int] = {c: 0 for c in _COLOUR_TO_CATEGORY}
        for r, g, b in pixels:
            colour_name = ImageSearchService._closest_colour_name(r, g, b)
            colour_buckets[colour_name] = colour_buckets.get(colour_name, 0) + 1

        top = sorted(colour_buckets, key=colour_buckets.get, reverse=True)[:n_colours]  # type: ignore[arg-type]
        return [c for c in top if colour_buckets[c] > 0]

    @staticmethod
    def _closest_colour_name(r: int, g: int, b: int) -> str:
        named: dict[str, tuple[int, int, int]] = {
            "red": (220, 50, 50),
            "blue": (50, 100, 200),
            "black": (30, 30, 30),
            "white": (230, 230, 230),
            "green": (50, 160, 80),
            "yellow": (230, 200, 50),
            "brown": (140, 80, 40),
            "gray": (130, 130, 130),
            "pink": (220, 130, 160),
            "orange": (220, 130, 50),
        }
        best, best_dist = "gray", float("inf")
        for name, (nr, ng, nb) in named.items():
            dist = math.sqrt((r - nr) ** 2 + (g - ng) ** 2 + (b - nb) ** 2)
            if dist < best_dist:
                best, best_dist = name, dist
        return best

    @staticmethod
    def _get_brightness(image_bytes: bytes) -> str:
        try:
            from PIL import Image  # type: ignore[import]
            img = Image.open(io.BytesIO(image_bytes)).convert("L")
            avg = sum(img.getdata()) / max(len(list(img.getdata())), 1)
            if avg > 180:
                return "bright"
            if avg > 80:
                return "normal"
            return "dark"
        except Exception:
            return "unknown"

    @staticmethod
    def _infer_categories(dominant_colours: list[str]) -> list[str]:
        cats: list[str] = []
        for colour in dominant_colours:
            cats.extend(_COLOUR_TO_CATEGORY.get(colour, []))
        # deduplicate while preserving order
        seen: set[str] = set()
        result: list[str] = []
        for c in cats:
            if c not in seen:
                result.append(c)
                seen.add(c)
        return result


image_search_service = ImageSearchService()
