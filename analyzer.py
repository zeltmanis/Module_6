import numpy as np
from pricing_models import (
    revenue_standard_monthly,
    revenue_standard_yearly,
    revenue_premium_monthly,
    revenue_premium_yearly,
    # revenue_usage_based,  # optional extra plan
)


def evaluate_plans(users, params):
    """
    users: list of {"id": ..., "usage_gb": ...}
    params: config dict

    Returns:
        {
          "Standard Monthly": {
              "total_revenue": ...,
              "total_profit": ...,
              "avg_revenue": ...,
              "avg_profit": ...,
              "revenue_variance": ...,
              "profit_variance": ...,
              "price_per_gb_std": ...,
              "price_per_gb_mean": ...,
          },
          ...
        }
    """

    cost_ratio = float(params["cost_ratio"])

    plans = {
        "Standard Monthly": revenue_standard_monthly,
        "Standard Yearly": revenue_standard_yearly,
        "Premium Monthly": revenue_premium_monthly,
        "Premium Yearly": revenue_premium_yearly,
        # "Usage-Based": revenue_usage_based,  # uncomment if you want this plan too
    }

    results = {}

    for name, revenue_fn in plans.items():
        per_user_revenue = []
        per_user_profit = []
        price_per_gb = []

        for user in users:
            usage = user["usage_gb"]
            rev = float(revenue_fn(usage, params))
            cost = rev * cost_ratio
            profit = rev - cost

            per_user_revenue.append(rev)
            per_user_profit.append(profit)

            if usage > 0:
                price_per_gb.append(rev / usage)
            else:
                price_per_gb.append(0.0)

        per_user_revenue = np.array(per_user_revenue, dtype=float)
        per_user_profit = np.array(per_user_profit, dtype=float)
        price_per_gb = np.array(price_per_gb, dtype=float)

        results[name] = {
            "total_revenue": float(per_user_revenue.sum()),
            "total_profit": float(per_user_profit.sum()),
            "avg_revenue": float(per_user_revenue.mean()),
            "avg_profit": float(per_user_profit.mean()),
            "revenue_variance": float(per_user_revenue.var()),
            "profit_variance": float(per_user_profit.var()),
            "price_per_gb_std": float(price_per_gb.std()),
            "price_per_gb_mean": float(price_per_gb.mean()),
        }

    return results
