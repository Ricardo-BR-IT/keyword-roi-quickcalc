import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

def test_calculate_keyword_roi_precision():
    """Test ROI calculation with standard inputs and verify numeric invariants."""
    payload = {
        "ad_budget": 500,
        "conversion_rate": 0.02,
        "average_order_value": 120
    }
    result = execute_action("calculate_keyword_roi", payload, {})
    
    metrics = result["metrics"]
    # Clicks: 500 / 1.5 = 333.3333
    # Conversions: 333.3333 * 0.02 = 6.6667
    # Revenue: 6.6667 * 120 = 800.00
    # Profit: 800 - 500 = 300.00
    # ROI: (300 / 500) * 100 = 60.00
    assert metrics["estimated_clicks"] == 333.3333
    assert metrics["estimated_conversions"] == 6.6667
    assert metrics["total_revenue"] == 800.00
    assert metrics["net_profit"] == 300.00
    assert metrics["roi_percentage"] == 60.00
    assert "timestamp" in result

def test_secondary_actions_edge_cases():
    """Test fetch_keyword_benchmarks and save_user_session with B2B scenarios."""
    # Test benchmarks
    res_bench = execute_action("fetch_keyword_benchmarks", {"industry": "saas"}, {})
    assert res_bench["avg_conversion_rate"] == 0.04
    
    # Test session sync
    ctx = {"access_token": "valid_token_123"}
    payload = {"user_id": "u_99", "prefs": {"theme": "dark"}}
    res_session = execute_action("save_user_session", payload, ctx)
    assert res_session["status"] == "synced"
    assert len(res_session["session_id"]) == 16
    
    # Test local fallback
    res_local = execute_action("save_user_session", payload, {})
    assert res_local["status"] == "local_only"

def test_handle_webhook_verification():
    """Test webhook handling with valid event types and signature logic."""
    payload = {"alert_id": "a_1", "keyword": "running shoes"}
    ctx = {"webhook_secret": "super_secret_key"}
    
    result = handle_webhook("keyword_alert.triggered", payload, ctx)
    
    assert result["handled"] is True
    assert result["signature_verified"] is True
    assert result["action_taken"] == "notify_user_dashboard"
    assert "processed_at" in result

def test_boundary_and_invalid_values():
    """Test resilience against zero values and unknown actions."""
    # Zero budget should return 0 ROI instead of crashing
    payload = {
        "ad_budget": 0,
        "conversion_rate": 0.05,
        "average_order_value": 100
    }
    result = execute_action("calculate_keyword_roi", payload, {})
    assert result["metrics"]["roi_percentage"] == 0.0
    
    # Missing required fields should raise ValueError
    with pytest.raises(ValueError, match="Missing required field"):
        execute_action("calculate_keyword_roi", {"ad_budget": 100}, {})
        
    # Unknown action
    unknown = execute_action("delete_database", {}, {})
    assert unknown["error"] == "Unknown action"
    
    # Unsupported webhook event
    webhook_res = handle_webhook("malicious.event", {}, {})
    assert webhook_res["handled"] is False
    assert webhook_res["reason"] == "unsupported_event"

def test_input_type_coercion():
    """Verify that string-based numeric inputs are handled correctly."""
    payload = {
        "ad_budget": "1000.50",
        "conversion_rate": "0.1",
        "average_order_value": "50"
    }
    result = execute_action("calculate_keyword_roi", payload, {})
    # 1000.50 / 1.5 = 667.0
    # 667.0 * 0.1 = 66.7
    # 66.7 * 50 = 3335.0
    assert result["metrics"]["total_revenue"] == 3335.00
    assert result["metrics"]["net_profit"] == 2334.50