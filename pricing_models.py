def revenue_standard_monthly(usage_gb: int, params: dict) -> float:
    """Flat per-user monthly price."""
    return float(params["standard_monthly_price"])


def revenue_standard_yearly(usage_gb: int, params: dict) -> float:
    """
    Standard yearly subscription:
    apply discount to monthly price, but treat as equivalent monthly revenue.
    """
    monthly = float(params["standard_monthly_price"])
    discount = float(params["yearly_discount"])
    return monthly * discount


def revenue_premium_monthly(usage_gb: int, params: dict) -> float:
    """Premium monthly subscription flat price."""
    return float(params["premium_monthly_price"])


def revenue_premium_yearly(usage_gb: int, params: dict) -> float:
    """Premium yearly with discount → equivalent monthly revenue per user."""
    monthly = float(params["premium_monthly_price"])
    discount = float(params["premium_yearly_discount"])
    return monthly * discount


def revenue_usage_based(usage_gb: int, params: dict) -> float:
    """Optional: pure usage-based pricing (price per GB)."""
    price_per_unit = float(params["price_per_unit"])
    return float(usage_gb) * price_per_unit
