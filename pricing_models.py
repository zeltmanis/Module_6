def _standard_hybrid_price(usage_gb: int, params: dict, monthly_base: float) -> float:
    """
    Standard plan: flat fee + overage for usage above included GB.
    """
    included = float(params["standard_included_gb"])
    over_price = float(params["standard_overage_price"])
    usage = float(usage_gb)

    over_usage = max(0.0, usage - included)
    return monthly_base + over_usage * over_price


def _premium_hybrid_price(usage_gb: int, params: dict, monthly_base: float) -> float:
    """
    Premium plan: flat fee + overage for usage above included GB.
    """
    included = float(params["premium_included_gb"])
    over_price = float(params["premium_overage_price"])
    usage = float(usage_gb)

    over_usage = max(0.0, usage - included)
    return monthly_base + over_usage * over_price


def revenue_standard_monthly(usage_gb: int, params: dict) -> float:
    """
    Standard Monthly:
      - Flat fee: standard_monthly_price
      - Included: standard_included_gb
      - Overage: standard_overage_price €/GB above included
    """
    monthly = float(params["standard_monthly_price"])
    return _standard_hybrid_price(usage_gb, params, monthly_base=monthly)


def revenue_standard_yearly(usage_gb: int, params: dict) -> float:
    """
    Standard Yearly:
      - Base: standard_monthly_price * yearly_discount
      - Same included GB & overage as Standard Monthly.
    """
    monthly = float(params["standard_monthly_price"])
    discount = float(params["yearly_discount"])
    effective_monthly = monthly * discount
    return _standard_hybrid_price(usage_gb, params, monthly_base=effective_monthly)


def revenue_premium_monthly(usage_gb: int, params: dict) -> float:
    """
    Premium Monthly:
      - Flat fee: premium_monthly_price
      - Included: premium_included_gb
      - Overage: premium_overage_price €/GB above included
    """
    monthly = float(params["premium_monthly_price"])
    return _premium_hybrid_price(usage_gb, params, monthly_base=monthly)


def revenue_premium_yearly(usage_gb: int, params: dict) -> float:
    """
    Premium Yearly:
      - Base: premium_monthly_price * premium_yearly_discount
      - Same included GB & overage as Premium Monthly.
    """
    monthly = float(params["premium_monthly_price"])
    discount = float(params["premium_yearly_discount"])
    effective_monthly = monthly * discount
    return _premium_hybrid_price(usage_gb, params, monthly_base=effective_monthly)


def revenue_usage_based(usage_gb: int, params: dict) -> float:
    """
    Optional: pure usage-based pricing (not used in your main flow now).
    """
    price_per_unit = float(params["price_per_unit"])
    return float(usage_gb) * price_per_unit
