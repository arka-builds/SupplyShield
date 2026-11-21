from run_mysql_analytics import SUPPLIER_QUERY


def test_supplier_query_exposes_average_late_days_for_risk_register():
    assert "AS average_late_days" in SUPPLIER_QUERY
    assert "AS average_delay_days" not in SUPPLIER_QUERY
