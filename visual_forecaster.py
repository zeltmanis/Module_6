"""
Visualization utilities for the subscription simulator.

All functions accept plain NumPy arrays and Python data structures produced by
forecaster.py, and save figures to disk for easy inclusion in reports.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

import matplotlib

matplotlib.use("Agg")  # headless-friendly
import matplotlib.pyplot as plt
import numpy as np


def _maybe_save_or_show(filename: str | None):
    if filename:
        plt.savefig(filename, bbox_inches="tight")
    else:
        plt.show()
    plt.close()


def plot_user_forecast(
    user_history: Sequence[float],
    forecast_next: float,
    forecast_diag: Dict[str, float],
    filename: str | None = None,
):
    """Line plot of historical users with next-period forecast."""
    x_hist = np.arange(len(user_history))
    plt.figure(figsize=(8, 4))
    plt.plot(x_hist, user_history, marker="o", label="Historical users")
    plt.scatter(len(user_history), forecast_next, color="red", label="Forecast next")
    plt.title("User History and Next Forecast")
    plt.xlabel("Period")
    plt.ylabel("Active users")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.6)
    txt = f"p_up={forecast_diag.get('p_up', 0):.2f}\nmu_up={forecast_diag.get('mu_up', 0):.2f}\nmu_down={forecast_diag.get('mu_down', 0):.2f}"
    plt.annotate(txt, xy=(0.02, 0.98), xycoords="axes fraction", va="top", fontsize=9,
                 bbox=dict(boxstyle="round", fc="white", ec="gray", alpha=0.8))
    _maybe_save_or_show(filename)


def plot_delta_histogram(
    user_history: Sequence[float],
    mu_up: float,
    mu_down: float,
    filename: str | None = None,
):
    """Histogram of user deltas with markers for average up/down changes."""
    arr = np.asarray(user_history, dtype=float)
    deltas = arr[1:] - arr[:-1]
    plt.figure(figsize=(7, 4))
    plt.hist(deltas, bins=15, color="#6699cc", alpha=0.8, edgecolor="white")
    plt.axvline(mu_up, color="green", linestyle="--", label=f"mu_up={mu_up:.2f}")
    plt.axvline(mu_down, color="red", linestyle="--", label=f"mu_down={mu_down:.2f}")
    plt.title("Distribution of User Deltas")
    plt.xlabel("Delta")
    plt.ylabel("Frequency")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)


def plot_poisson_usage(
    per_user_requests: np.ndarray,
    lambda_per_user: float,
    filename: str | None = None,
):
    """Histogram of per-user requests with expected lambda and simulated mean."""
    plt.figure(figsize=(7, 4))
    plt.hist(per_user_requests, bins=15, color="#88c999", alpha=0.8, edgecolor="white")
    plt.axvline(lambda_per_user, color="black", linestyle="--", label=f"lambda={lambda_per_user:.2f}")
    plt.axvline(per_user_requests.mean(), color="purple", linestyle="-.", label=f"sim mean={per_user_requests.mean():.2f}")
    plt.title("Per-user Request Distribution (Poisson)")
    plt.xlabel("Requests")
    plt.ylabel("Count")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)


def plot_revenue_boxplot(
    per_user_requests: np.ndarray,
    plans,
    filename: str | None = None,
):
    """Boxplot of per-user revenue across plans."""
    data = [plan.revenue_breakdown(per_user_requests) for plan in plans]
    plt.figure(figsize=(8, 4))
    plt.boxplot(data, labels=[p.name for p in plans], showfliers=False)
    plt.title("Per-user Revenue by Plan")
    plt.ylabel("Revenue per user")
    plt.xticks(rotation=20, ha="right")
    plt.grid(True, axis="y", linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)


def plot_profit_distribution(
    raw_profits: Dict[str, List[float]],
    filename: str | None = None,
):
    """Histogram overlay of profit distributions across plans."""
    plt.figure(figsize=(8, 5))
    bins = 30
    for name, profits in raw_profits.items():
        plt.hist(profits, bins=bins, alpha=0.35, label=name)
    plt.title("Profit Distribution (Monte Carlo)")
    plt.xlabel("Profit")
    plt.ylabel("Frequency")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)


def plot_profit_risk_scatter(
    summary: Dict[str, Dict[str, float]],
    filename: str | None = None,
):
    """Scatter of mean profit vs std dev per plan."""
    plt.figure(figsize=(7, 5))
    for name, stats in summary.items():
        plt.scatter(stats["std"], stats["mean"], label=name)
        plt.annotate(name, (stats["std"], stats["mean"]), textcoords="offset points", xytext=(5, 5), fontsize=8)
    plt.xlabel("Profit std dev (risk)")
    plt.ylabel("Mean profit")
    plt.title("Profit vs Risk")
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.legend()
    _maybe_save_or_show(filename)


def plot_fairness_bars(fairness: Dict[str, Dict[str, float]], filename: str | None = None):
    """Grouped bars of heavy vs light average price per request."""
    names = list(fairness.keys())
    heavy_vals = [fairness[n]["heavy_avg_price_per_request"] for n in names]
    light_vals = [fairness[n]["light_avg_price_per_request"] for n in names]

    x = np.arange(len(names))
    width = 0.35
    plt.figure(figsize=(9, 5))
    plt.bar(x - width / 2, heavy_vals, width, label="Heavy")
    plt.bar(x + width / 2, light_vals, width, label="Light")
    plt.xticks(x, names, rotation=25, ha="right")
    plt.ylabel("Avg price per request")
    plt.title("Fairness: Heavy vs Light Users")
    plt.legend()
    plt.grid(True, axis="y", linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)


def plot_fairness_ratio(fairness: Dict[str, Dict[str, float]], filename: str | None = None):
    """Bar plot of heavy/light price ratio (ratio < 1 favors heavy users)."""
    names = list(fairness.keys())
    ratios = [fairness[n]["price_ratio"] for n in names]
    plt.figure(figsize=(9, 4))
    plt.bar(names, ratios, color="#6c8cd5", alpha=0.8)
    plt.axhline(1.0, color="red", linestyle="--", label="Parity")
    plt.xticks(rotation=25, ha="right")
    plt.ylabel("Price ratio (heavy / light)")
    plt.title("Fairness Ratio by Plan")
    plt.legend()
    plt.grid(True, axis="y", linestyle="--", alpha=0.5)
    _maybe_save_or_show(filename)
