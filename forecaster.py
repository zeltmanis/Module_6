"""
Self-contained subscription simulator with:
- Laplace-based user forecast (deterministic or stochastic)
- Poisson usage model per user
- Multiple pricing plans (flat, pay-per-use, tiered)
- Cost-driven automatic plan designer for four tiered SKUs
- Monte Carlo simulation
- CSV logging
- Fairness analysis for heavy vs light users

Modeling assumption (cashflow period):
- We treat one simulation period as ONE MONTH.
- Yearly plans are amortized monthly: yearly_fee / 12 is collected per period,
  and included requests are also divided by 12. This keeps revenue and cost
  on the same time scale and avoids annual fees being counted against one
  month's cost.
"""

from __future__ import annotations

import csv
import os
from abc import ABC, abstractmethod
from typing import Dict, List, Tuple

import numpy as np
from visual_forecaster import (
    plot_delta_histogram,
    plot_fairness_bars,
    plot_fairness_ratio,
    plot_poisson_usage,
    plot_profit_distribution,
    plot_profit_risk_scatter,
    plot_revenue_boxplot,
    plot_user_forecast,
)


# ------------------------------ User forecast ------------------------------ #
def forecast_next_active_users(
    users: List[float],
    use_laplace: bool = True,
    stochastic: bool = False,
    random_state: int | None = None,
) -> Tuple[float, Dict[str, float]]:
    """
    Forecast next-period active users using Laplace-smoothed up/down probability.

    Steps:
    - compute deltas, split into up/down counts and magnitudes
    - estimate p_up via Laplace rule (or plain MLE)
    - deterministic: use expected change (p_up * mu_up + (1 - p_up) * mu_down)
    - stochastic: sample one path (up/down) based on p_up using mean deltas
    """
    arr = np.array(users, dtype=float)
    if len(arr) < 2:
        raise ValueError("Need at least 2 data points to compute changes.")

    deltas = arr[1:] - arr[:-1]
    up_mask = deltas > 0
    down_mask = deltas < 0
    k_up = up_mask.sum()
    k_down = down_mask.sum()
    n = k_up + k_down

    if n == 0:
        diagnostics = {
            "p_up": 0.5,
            "mu_up": 0.0,
            "mu_down": 0.0,
            "expected_change": 0.0,
            "sampled_change": 0.0,
            "direction": "flat",
            "mode": "no_change_history",
            "k_up": int(k_up),
            "k_down": int(k_down),
            "n_nonzero": int(n),
            "forecast_next": float(arr[-1]),
        }
        return float(arr[-1]), diagnostics

    p_up = (k_up + 1) / (n + 2) if use_laplace else k_up / n
    up_changes = deltas[up_mask]
    down_changes = deltas[down_mask]
    mu_up = up_changes.mean() if len(up_changes) > 0 else 0.0
    mu_down = down_changes.mean() if len(down_changes) > 0 else 0.0
    expected_change = p_up * mu_up + (1 - p_up) * mu_down
    last_value = float(arr[-1])

    if stochastic:
        rng = np.random.default_rng(random_state)
        sampled_change = mu_up if rng.random() < p_up else mu_down
        direction = "up" if sampled_change == mu_up else "down"
        forecast_next = last_value + sampled_change
        mode = "stochastic"
    else:
        sampled_change = expected_change
        direction = "expected_mix"
        forecast_next = last_value + expected_change
        mode = "deterministic"

    diagnostics = {
        "p_up": p_up,
        "mu_up": mu_up,
        "mu_down": mu_down,
        "expected_change": expected_change,
        "sampled_change": sampled_change,
        "direction": direction,
        "mode": mode,
        "k_up": int(k_up),
        "k_down": int(k_down),
        "n_nonzero": int(n),
        "forecast_next": forecast_next,
    }
    return forecast_next, diagnostics


# ------------------------------ Usage model -------------------------------- #
class UsageModelPoisson:
    """
    Poisson usage model:
    For each active user i, requests_i ~ Poisson(lambda_per_user).
    lambda_per_user is the expected requests per user PER SIMULATION PERIOD
    (here: per month, consistent with pricing and cost assumptions).
    """

    def __init__(self, lambda_per_user: float):
        if lambda_per_user < 0:
            raise ValueError("lambda_per_user must be non-negative.")
        self.lambda_per_user = float(lambda_per_user)

    def simulate_requests(self, n_users: int, random_state: int | None = None):
        if n_users < 0:
            raise ValueError("n_users must be non-negative.")
        rng = np.random.default_rng(random_state)
        per_user_requests = rng.poisson(self.lambda_per_user, size=n_users)
        total_requests = int(per_user_requests.sum())
        return per_user_requests, total_requests


# ------------------------------ Pricing plans ------------------------------ #
class SubscriptionPlan(ABC):
    """Abstract base class for pricing models."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def revenue(self, per_user_requests: np.ndarray) -> float:
        raise NotImplementedError

    @abstractmethod
    def revenue_breakdown(self, per_user_requests: np.ndarray) -> np.ndarray:
        """Vector of revenue per user, used for fairness analysis."""
        raise NotImplementedError


class FlatRatePlan(SubscriptionPlan):
    """Flat monthly fee per user."""

    def __init__(self, name: str, monthly_fee: float):
        super().__init__(name)
        self.monthly_fee = float(monthly_fee)

    def revenue_breakdown(self, per_user_requests: np.ndarray) -> np.ndarray:
        return np.full_like(per_user_requests, self.monthly_fee, dtype=float)

    def revenue(self, per_user_requests: np.ndarray) -> float:
        return float(self.revenue_breakdown(per_user_requests).sum())


class PayPerUsePlan(SubscriptionPlan):
    """Pure usage-based pricing."""

    def __init__(self, name: str, price_per_request: float):
        super().__init__(name)
        self.price_per_request = float(price_per_request)

    def revenue_breakdown(self, per_user_requests: np.ndarray) -> np.ndarray:
        return per_user_requests * self.price_per_request

    def revenue(self, per_user_requests: np.ndarray) -> float:
        return float(self.revenue_breakdown(per_user_requests).sum())


class TieredPlan(SubscriptionPlan):
    """
    Tiered plan:
    - base_fee per period covers included_requests
    - overage charged per request beyond included_requests
    """

    def __init__(self, name: str, base_fee: float, included_requests: int, overage_price: float):
        super().__init__(name)
        self.base_fee = float(base_fee)
        self.included_requests = int(included_requests)
        self.overage_price = float(overage_price)

    def revenue_breakdown(self, per_user_requests: np.ndarray) -> np.ndarray:
        overages = np.clip(per_user_requests - self.included_requests, 0, None)
        return self.base_fee + overages * self.overage_price

    def revenue(self, per_user_requests: np.ndarray) -> float:
        return float(self.revenue_breakdown(per_user_requests).sum())


# --------------------------- Plan design helper ---------------------------- #
def design_plans_from_cost(
    lambda_per_user: float,
    cost_per_request: float,
    std_markup: float = 4.0,
    prem_markup: float = 7.0,
    yearly_discount: float = 0.15,
    std_included_factor: float = 1.2,
    prem_included_factor: float = 3.0,
    overage_markup: float = 3.0,
):
    """
    Design four plans based on cost structure and expected usage:
    Premium Monthly, Premium Yearly, Standard Monthly, Standard Yearly.
    - Standard: lower base fee, smaller included requests, higher overage
    - Premium: higher base fee, larger included requests, lower overage
    - Yearly plans are amortized monthly (fee/12, included/12) to stay
      aligned with monthly simulation periods; yearly_discount applies
      to the annual commitment.
    """
    if lambda_per_user <= 0 or cost_per_request <= 0:
        raise ValueError("lambda_per_user and cost_per_request must be positive.")

    expected_cost_per_user = lambda_per_user * cost_per_request

    std_monthly_fee = expected_cost_per_user * std_markup
    std_included = int(round(lambda_per_user * std_included_factor))
    std_overage = cost_per_request * overage_markup

    prem_monthly_fee = expected_cost_per_user * prem_markup
    prem_included = int(round(lambda_per_user * prem_included_factor))
    prem_overage = cost_per_request * overage_markup * 0.8  # premium gets cheaper overage

    discount = 1.0 - yearly_discount
    # Amortize yearly fees/inclusions over 12 months to match monthly period
    std_yearly_fee = (std_monthly_fee * 12 * discount) / 12.0
    prem_yearly_fee = (prem_monthly_fee * 12 * discount) / 12.0

    std_yearly_included = max(1, int(round(std_included * 12 / 12.0)))
    prem_yearly_included = max(1, int(round(prem_included * 12 / 12.0)))

    premium_monthly = TieredPlan("Premium Monthly", prem_monthly_fee, prem_included, prem_overage)
    premium_yearly = TieredPlan("Premium Yearly", prem_yearly_fee, prem_yearly_included, prem_overage)
    standard_monthly = TieredPlan("Standard Monthly", std_monthly_fee, std_included, std_overage)
    standard_yearly = TieredPlan("Standard Yearly", std_yearly_fee, std_yearly_included, std_overage)

    plans = [premium_monthly, premium_yearly, standard_monthly, standard_yearly]
    params = {
        "expected_cost_per_user": expected_cost_per_user,
        "std_monthly_fee": std_monthly_fee,
        "prem_monthly_fee": prem_monthly_fee,
        "std_yearly_fee": std_yearly_fee,
        "prem_yearly_fee": prem_yearly_fee,
        "std_included": std_included,
        "prem_included": prem_included,
        "std_overage": std_overage,
        "prem_overage": prem_overage,
        "std_yearly_included": std_yearly_included,
        "prem_yearly_included": prem_yearly_included,
        "std_markup": std_markup,
        "prem_markup": prem_markup,
        "yearly_discount": yearly_discount,
        "std_included_factor": std_included_factor,
        "prem_included_factor": prem_included_factor,
        "overage_markup": overage_markup,
    }
    return plans, params


# ------------------------------- Simulator --------------------------------- #
class SubscriptionSimulator:
    """
    Glue components:
    - forecast next active users
    - simulate Poisson usage
    - compute cost, revenue, profit for each plan
    """

    def __init__(self, usage_model: UsageModelPoisson, cost_per_request: float):
        self.usage_model = usage_model
        self.cost_per_request = float(cost_per_request)

    def simulate_one_period(
        self,
        user_history: List[float],
        plans: List[SubscriptionPlan],
        user_forecast_stochastic: bool = False,
        usage_random_state: int | None = None,
        forecast_random_state: int | None = None,
    ):
        forecast_users, forecast_diag = forecast_next_active_users(
            user_history,
            use_laplace=True,
            stochastic=user_forecast_stochastic,
            random_state=forecast_random_state,
        )
        n_users = max(0, int(round(forecast_users)))
        per_user_requests, total_requests = self.usage_model.simulate_requests(
            n_users,
            random_state=usage_random_state,
        )
        cost = float(total_requests * self.cost_per_request)

        plan_results = {}
        for plan in plans:
            rev = float(plan.revenue(per_user_requests))
            profit = rev - cost
            plan_results[plan.name] = {
                "revenue": rev,
                "profit": profit,
            }

        return {
            "n_users": n_users,
            "per_user_requests": per_user_requests,
            "total_requests": total_requests,
            "cost": cost,
            "plans": plan_results,
            "user_forecast_info": forecast_diag,
        }


# ----------------------------- Monte Carlo --------------------------------- #
def run_many_simulations(
    simulator: SubscriptionSimulator,
    user_history: List[float],
    plans: List[SubscriptionPlan],
    n_runs: int = 500,
    seed_offset: int = 0,
    return_raw: bool = False,
) -> Dict[str, Dict[str, float]]:
    """
    Run many stochastic simulations and summarize profit distribution.
    Returns:
      summary: {plan_name: {"mean": ..., "std": ..., "min": ..., "max": ...}}
      raw_profits (optional): {plan_name: [profit_i]}
    """
    profits = {plan.name: [] for plan in plans}
    raw_results = []

    for i in range(n_runs):
        res = simulator.simulate_one_period(
            user_history=user_history,
            plans=plans,
            user_forecast_stochastic=True,
            usage_random_state=seed_offset + i,
            forecast_random_state=seed_offset + i + 10_000,
        )
        raw_results.append(res)
        for plan in plans:
            profits[plan.name].append(res["plans"][plan.name]["profit"])

    summary = {}
    for name, values in profits.items():
        arr = np.array(values, dtype=float)
        summary[name] = {
            "mean": float(arr.mean()),
            "std": float(arr.std()),
            "min": float(arr.min()),
            "max": float(arr.max()),
        }
    return {"summary": summary, "raw_profits": profits if return_raw else None, "results": raw_results}


# ----------------------------- CSV utilities ------------------------------- #
def save_results_to_csv(results: Dict, filename: str, plans: List[SubscriptionPlan]):
    """
    Append simulation results to CSV. Writes header if file absent.
    Columns: active_users,total_requests,cost,<plan>_revenue,<plan>_profit,...
    """
    file_exists = os.path.exists(filename)
    fieldnames = ["active_users", "total_requests", "cost"]
    for plan in plans:
        fieldnames.extend([f"{plan.name}_revenue", f"{plan.name}_profit"])

    row = {
        "active_users": results["n_users"],
        "total_requests": results["total_requests"],
        "cost": results["cost"],
    }
    for plan in plans:
        plan_res = results["plans"][plan.name]
        row[f"{plan.name}_revenue"] = plan_res["revenue"]
        row[f"{plan.name}_profit"] = plan_res["profit"]

    with open(filename, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def save_many_results_to_csv(results_list: List[Dict], filename: str, plans: List[SubscriptionPlan]):
    """
    Append many simulation results to CSV with run_id column.
    """
    file_exists = os.path.exists(filename)
    fieldnames = ["run_id", "active_users", "total_requests", "cost"]
    for plan in plans:
        fieldnames.extend([f"{plan.name}_revenue", f"{plan.name}_profit"])

    with open(filename, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        for idx, res in enumerate(results_list):
            row = {
                "run_id": idx,
                "active_users": res["n_users"],
                "total_requests": res["total_requests"],
                "cost": res["cost"],
            }
            for plan in plans:
                plan_res = res["plans"][plan.name]
                row[f"{plan.name}_revenue"] = plan_res["revenue"]
                row[f"{plan.name}_profit"] = plan_res["profit"]
            writer.writerow(row)


# --------------------------- Fairness analysis ----------------------------- #
def compute_fairness(per_user_requests: np.ndarray, plans: List[SubscriptionPlan]):
    """
    Compare average price per request for heavy (top 20%) vs light (bottom 20%) users.
    Returns {plan_name: {heavy_avg_price_per_request, light_avg_price_per_request, cheaper_for}}
    """
    if len(per_user_requests) == 0:
        return {}

    n_users = len(per_user_requests)
    k = max(1, int(0.2 * n_users))

    sorted_indices = np.argsort(per_user_requests)
    light_idx = sorted_indices[:k]
    heavy_idx = sorted_indices[-k:]

    fairness = {}
    for plan in plans:
        rev_per_user = plan.revenue_breakdown(per_user_requests)
        heavy_requests = per_user_requests[heavy_idx].sum()
        light_requests = per_user_requests[light_idx].sum()
        heavy_rev = rev_per_user[heavy_idx].sum()
        light_rev = rev_per_user[light_idx].sum()

        heavy_avg = heavy_rev / heavy_requests if heavy_requests > 0 else float("inf")
        light_avg = light_rev / light_requests if light_requests > 0 else float("inf")

        ratio = heavy_avg / light_avg if light_avg not in (0, float("inf")) else float("inf")

        if abs(heavy_avg - light_avg) < 1e-9:
            cheaper_for = "equal"
        else:
            cheaper_for = "heavy" if heavy_avg < light_avg else "light"

        fairness[plan.name] = {
            "heavy_avg_price_per_request": heavy_avg,
            "light_avg_price_per_request": light_avg,
            "price_ratio": ratio,
            "cheaper_for": cheaper_for,
        }
    return fairness


# ---------------------------------- Main ----------------------------------- #
def main():
    # Pipeline:
    # 1) Forecast next-period active users (Laplace up/down, deterministic or stochastic)
    # 2) Simulate per-user Poisson usage for that period (monthly)
    # 3) Compute cost and revenue for multiple plans (flat, payg, tiered; auto-designed)
    # 4) Compare via single run + Monte Carlo, assess fairness, log CSV.

    # Historical user data
    historical_users = [1200, 1250, 1230, 1300, 1290, 1350, 1400, 1425, 1500]

    lambda_per_user = 18.0  # expected requests per user per MONTH
    cost_per_request = 0.002  # infra cost per request

    # Core models
    usage_model = UsageModelPoisson(lambda_per_user=lambda_per_user)
    simulator = SubscriptionSimulator(usage_model=usage_model, cost_per_request=cost_per_request)

    # Generate four tiered plans based on costs
    tiered_plans, plan_params = design_plans_from_cost(
        lambda_per_user=lambda_per_user,
        cost_per_request=cost_per_request,
        std_markup=4.0,
        prem_markup=7.0,
        yearly_discount=0.15,
        std_included_factor=1.2,
        prem_included_factor=3.0,
        overage_markup=3.0,
    )

    # Add flat and pay-per-use options
    expected_cost_per_user = plan_params["expected_cost_per_user"]
    flat_price = expected_cost_per_user * 6.0  # moderate markup
    usage_price = cost_per_request * 4.0
    flat_plan = FlatRatePlan("Flat Rate", monthly_fee=flat_price)
    payg_plan = PayPerUsePlan("Pay Per Use", price_per_request=usage_price)

    all_plans = tiered_plans + [flat_plan, payg_plan]

    # Single simulation (deterministic user forecast)
    single_result = simulator.simulate_one_period(
        user_history=historical_users,
        plans=all_plans,
        user_forecast_stochastic=False,
        usage_random_state=123,
        forecast_random_state=42,
    )

    print("=== Single Simulation ===")
    print(f"Predicted users: {single_result['n_users']}")
    print(f"Total requests:  {single_result['total_requests']}")
    print(f"Total cost:      {single_result['cost']:.4f}")
    for name, info in single_result["plans"].items():
        print(f"- {name}: revenue={info['revenue']:.2f}, profit={info['profit']:.2f}")

    # Monte Carlo simulations
    mc_results = run_many_simulations(
        simulator=simulator,
        user_history=historical_users,
        plans=all_plans,
        n_runs=500,
        seed_offset=5000,
        return_raw=True,
    )
    summary = mc_results["summary"]

    # Identify best plan by expected profit
    best_plan = max(summary.items(), key=lambda kv: kv[1]["mean"])
    print("\n=== Profit Distribution (Monte Carlo) ===")
    for name, stats in summary.items():
        print(
            f"- {name:15s} mean={stats['mean']:.2f} std={stats['std']:.2f} "
            f"min={stats['min']:.2f} max={stats['max']:.2f}"
        )
    print(f"\nBest plan by expected profit: {best_plan[0]} (mean profit {best_plan[1]['mean']:.2f})")

    # Fairness analysis on the single run
    fairness = compute_fairness(single_result["per_user_requests"], all_plans)
    print("\n=== Fairness (heavy vs light users) ===")
    for name, info in fairness.items():
        print(
            f"- {name:15s} heavy_avg={info['heavy_avg_price_per_request']:.4f} "
            f"light_avg={info['light_avg_price_per_request']:.4f} "
            f"ratio={info['price_ratio']:.2f} cheaper_for={info['cheaper_for']}"
        )

    # CSV logging (single run)
    save_results_to_csv(single_result, filename="simulation_results.csv", plans=all_plans)
    # CSV logging (Monte Carlo runs)
    save_many_results_to_csv(mc_results["results"], filename="simulation_results_many.csv", plans=all_plans)
    print("\nResults appended to simulation_results.csv and simulation_results_many.csv")

    # Visualizations: saved to PNGs for report inclusion
    plot_user_forecast(
        historical_users,
        forecast_next=single_result["user_forecast_info"]["forecast_next"],
        forecast_diag=single_result["user_forecast_info"],
        filename="fig_user_forecast.png",
    )
    plot_delta_histogram(
        historical_users,
        mu_up=single_result["user_forecast_info"]["mu_up"],
        mu_down=single_result["user_forecast_info"]["mu_down"],
        filename="fig_user_deltas.png",
    )
    plot_poisson_usage(
        single_result["per_user_requests"],
        lambda_per_user=lambda_per_user,
        filename="fig_poisson_usage.png",
    )
    plot_revenue_boxplot(
        single_result["per_user_requests"],
        all_plans,
        filename="fig_revenue_boxplot.png",
    )
    if mc_results["raw_profits"]:
        plot_profit_distribution(mc_results["raw_profits"], filename="fig_profit_distribution.png")
    plot_profit_risk_scatter(summary, filename="fig_profit_risk.png")
    plot_fairness_bars(fairness, filename="fig_fairness_bars.png")
    plot_fairness_ratio(fairness, filename="fig_fairness_ratio.png")


if __name__ == "__main__":
    main()
