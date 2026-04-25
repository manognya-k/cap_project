from collections import Counter

from app.agents.workflow import ShoppingWorkflow
from app.services.data.seed_data import PRODUCT_FIXTURES
from app.services.ollama_service import ollama_service


def test_detects_broader_categories_and_use_cases():
    assert ShoppingWorkflow._detect_category("Need a power bank for travel") == "accessories"
    assert ShoppingWorkflow._detect_category("Looking for a tablet for study") == "tablets"
    assert ShoppingWorkflow._extract_use_case("Show me good travel essentials under 3000") == "travel"


def test_budget_extraction_supports_rupees_and_k_suffix():
    assert ollama_service.extract_budget("Need something under Rs 2,500") == 2500
    assert ollama_service.extract_budget("Show laptops within 25k") == 25000
    assert ollama_service.extract_budget("budget of 15000 for a phone") == 15000


def test_seed_data_contains_expanded_catalog_entries():
    product_ids = {product["product_id"] for product in PRODUCT_FIXTURES}
    assert {"P10041", "P10042", "P10043", "P10044", "P10045", "P10046", "P10047", "P10048"}.issubset(product_ids)


def test_every_top_level_category_has_at_least_five_products():
    counts = Counter(product["category"].split(" > ")[0] for product in PRODUCT_FIXTURES)
    assert all(count >= 5 for count in counts.values())
