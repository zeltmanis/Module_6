import numpy as np


def demand_factor(price: float, base_price: float, elasticity: float) -> float:
    """
    Simple exponential demand model.

    price > base_price => fewer users
    price < base_price => more users

    demand = exp( -elasticity * (price/base_price - 1) )
    """
    if base_price <= 0:
        return 1.0
    rel_change = (price / base_price) - 1.0
    return float(np.exp(-elasticity * rel_change))


def build_plan_base_prices(params: dict) -> dict:
    """
    Compute effective base price per plan (monthly equivalent).
    """
    standard_monthly = float(params["standard_monthly_price"])
    premium_monthly = float(params["premium_monthly_price"])
    yearly_disc = float(params["yearly_discount"])
    premium_yearly_disc = float(params["premium_yearly_discount"])

    return {
        "Standard Monthly": standard_monthly,
        "Standard Yearly": standard_monthly * yearly_disc,
        "Premium Monthly": premium_monthly,
        "Premium Yearly": premium_monthly * premium_yearly_disc,
    }


def evaluate_price_grid_for_plan(
    plan_name: str,
    base_price: float,
    base_users: int,
    cost_ratio: float,
    elasticity: float,
    price_multipliers=None,
):
    """
    For a single plan:
      - generate price candidates around base_price
      - compute effective users and profit at each price
      - return list of {price, users, total_profit}
    """
    if price_multipliers is None:
        price_multipliers = [0.5, 0.75, 1.0, 1.25, 1.5]

    results = []

    for m in price_multipliers:
        price = base_price * m
        df = demand_factor(price, base_price, elasticity)
        effective_users = int(round(base_users * df))

        revenue_per_user = price
        profit_per_user = price * (1.0 - cost_ratio)

        total_revenue = effective_users * revenue_per_user
        total_profit = effective_users * profit_per_user

        results.append(
            {
                "price": price,
                "users": effective_users,
                "total_revenue": total_revenue,
                "total_profit": total_profit,
            }
        )

    # best profit & best users
    best_profit = max(results, key=lambda r: r["total_profit"])
    best_users = max(results, key=lambda r: r["users"])

    return best_profit, best_users, results


def evaluate_price_grid_all_plans(params: dict, base_users: int):
    """
    Run price grid evaluation for all 4 subscription plans.
    Returns:
        {
          "Standard Monthly": {
             "best_profit": {...},
             "best_users": {...},
             "grid": [ {...}, ... ]
          },
          ...
        }
    """
    cost_ratio = float(params["cost_ratio"])
    elasticity = float(params.get("price_elasticity", 1.0))

    base_prices = build_plan_base_prices(params)

    all_results = {}

    for plan_name, base_price in base_prices.items():
        best_profit, best_users, grid = evaluate_price_grid_for_plan(
            plan_name=plan_name,
            base_price=base_price,
            base_users=base_users,
            cost_ratio=cost_ratio,
            elasticity=elasticity,
        )

        all_results[plan_name] = {
            "best_profit": best_profit,
            "best_users": best_users,
            "grid": grid,
            "base_price": base_price,
        }

    return all_results
