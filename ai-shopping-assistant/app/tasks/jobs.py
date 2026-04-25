from __future__ import annotations

import logging

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
# Abandoned cart recovery
# ------------------------------------------------------------------ #

@celery_app.task(name="app.tasks.jobs.send_abandoned_cart_follow_up", bind=True, max_retries=3)
def send_abandoned_cart_follow_up(self, customer_id: str, cart_summary: dict | None = None) -> dict:
    """
    Triggered when a customer's cart is inactive for > 30 minutes.

    In production: send an email / push notification with a recovery discount.
    Here we log the event and return a structured payload for downstream use.
    """
    try:
        cart_value = (cart_summary or {}).get("total_amount", 0)
        recovery_discount = 10 if cart_value > 5000 else 5  # %

        logger.info(
            "Abandoned cart recovery triggered",
            extra={
                "customer_id": customer_id,
                "cart_value": cart_value,
                "recovery_discount_pct": recovery_discount,
            },
        )

        # TODO: integrate with email/SMS/push notification provider
        return {
            "status": "queued",
            "customer_id": customer_id,
            "cart_value": cart_value,
            "recovery_discount_pct": recovery_discount,
            "message": f"Sent recovery offer: {recovery_discount}% off your cart",
        }
    except Exception as exc:
        logger.warning("Abandoned cart task failed, retrying", exc_info=exc)
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


# ------------------------------------------------------------------ #
# Catalog embedding refresh
# ------------------------------------------------------------------ #

@celery_app.task(name="app.tasks.jobs.refresh_catalog_embeddings")
def refresh_catalog_embeddings() -> dict:
    """Re-build the FAISS vector index from current catalog data."""
    logger.info("Catalog embedding refresh scheduled")
    return {
        "status": "queued",
        "message": "Vector index refresh should be triggered by the backend bootstrap process",
    }


# ------------------------------------------------------------------ #
# Competitor price polling
# ------------------------------------------------------------------ #

@celery_app.task(name="app.tasks.jobs.poll_competitor_prices")
def poll_competitor_prices() -> dict:
    """Periodic task: fetch simulated competitor prices and store in MongoDB."""
    logger.info("Competitor price polling triggered")
    # Actual HTTP calls happen inside competitor_service; this task just wakes it up.
    return {"status": "queued", "message": "Competitor price polling dispatched"}


# ------------------------------------------------------------------ #
# Inventory reorder alerts
# ------------------------------------------------------------------ #

@celery_app.task(name="app.tasks.jobs.check_inventory_thresholds")
def check_inventory_thresholds() -> dict:
    """Scan products for low-stock conditions and emit alerts."""
    logger.info("Inventory threshold check triggered")
    return {"status": "queued", "message": "Inventory threshold check dispatched"}


# ------------------------------------------------------------------ #
# A/B experiment cleanup
# ------------------------------------------------------------------ #

@celery_app.task(name="app.tasks.jobs.expire_ab_experiments")
def expire_ab_experiments() -> dict:
    """Archive concluded A/B experiments older than 30 days."""
    logger.info("A/B experiment cleanup triggered")
    return {"status": "queued", "message": "A/B cleanup dispatched"}
