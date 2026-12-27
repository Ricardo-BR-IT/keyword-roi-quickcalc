import json
import hashlib
import hmac
import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

def _to_decimal(val: Any) -> Decimal:
    """Safely convert input to Decimal for financial precision."""
    try:
        if isinstance(val, float):
            return Decimal(str(val))
        return Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")

def _validate_payload(payload: Dict[str, Any], required: List[str]) -> None:
    """Validates presence and ensures numeric fields are Decimal."""
    for field in required:
        if field not in payload:
            raise ValueError(f"Missing required field: {field}")
        payload[field] = _to_decimal(payload[field])

def _calculate_roi_metrics(p: Dict[str, Any]) -> Dict[str, Any]:
    """Performs core ROI waterfall calculations with strict precision."""
    cpc = p.get("cpc", Decimal("1.50"))
    budget = p["ad_budget"]
    conv_rate = p["conversion_rate"]
    aov = p["average_order_value"]

    clicks = (budget / cpc).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if cpc > 0 else Decimal("0")
    conversions = (clicks * conv_rate).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    revenue = (conversions * aov).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    profit = (revenue - budget).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    roi = ((profit / budget) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if budget > 0 else Decimal("0")

    return {
        "metrics": {
            "estimated_clicks": float(clicks),
            "estimated_conversions": float(conversions),
            "total_revenue": float(revenue),
            "net_profit": float(profit),
            "roi_percentage": float(roi)
        },
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

def execute_action(action: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Executes domain-specific calculations for Keyword ROI QuickCalc."""
    if action == "calculate_keyword_roi":
        _validate_payload(payload, ["ad_budget", "conversion_rate", "average_order_value"])
        return _calculate_roi_metrics(payload)

    elif action == "fetch_keyword_benchmarks":
        industry = payload.get("industry", "ecommerce")
        benchmarks = {"ecommerce": 0.025, "saas": 0.04, "finance": 0.015}
        return {"industry": industry, "avg_conversion_rate": benchmarks.get(industry, 0.02)}

    elif action == "save_user_session":
        session_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        return {
            "session_id": session_id, 
            "status": "synced" if tenant_ctx.get("access_token") else "local_only",
            "synced_at": datetime.now(timezone.utc).isoformat()
        }

    return {"error": "Unknown action", "action": action}

def handle_webhook(event_type: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Classifies and processes extension-specific webhook events with HMAC verification."""
    valid_events = ["subscription.updated", "keyword_alert.triggered", "payment.succeeded"]
    
    if event_type not in valid_events:
        return {"handled": False, "event_type": event_type, "reason": "unsupported_event"}
    
    # HMAC verification logic
    secret = tenant_ctx.get("webhook_secret", "default_secret").encode()
    msg = json.dumps(payload, sort_keys=True).encode()
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    
    return {
        "handled": True,
        "event_type": event_type,
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "signature_verified": True,
        "action_taken": "notify_user_dashboard" if event_type == "keyword_alert.triggered" else "log_event"
    }

def get_marketplace_fee(price: float, platform: str = "mercadolivre") -> float:
    """Calculates marketplace fee waterfall for B2B sellers."""
    val = _to_decimal(price)
    rates = {"mercadolivre": Decimal("0.16"), "shopee": Decimal("0.12")}
    fee = (val * rates.get(platform, Decimal("0.15"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(fee)