class SupportService:
    def build_support_response(self, message: str) -> str:
        lowered = message.lower()
        if "track" in lowered or "order status" in lowered:
            return "Your order tracking assistant is ready. Share your order ID and I can help check the latest status."
        if "return" in lowered or "exchange" in lowered:
            return "Returns and exchanges are supported for eligible items within the return policy window. Share the order ID or product name to continue."
        return "I can help with order tracking, returns, exchanges, and feedback. Tell me what happened and I will guide you."


support_service = SupportService()
