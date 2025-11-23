import matplotlib.pyplot as plt
import numpy as np


def plot_usage_histogram(users):
    """Histogram of user storage usage (GB)."""
    usage = np.array([u["usage_gb"] for u in users], dtype=int)

    plt.figure(figsize=(8, 5))
    plt.hist(usage, bins=20, edgecolor="black", alpha=0.7)
    plt.title("Distribution of User Storage Usage (GB per month)")
    plt.xlabel("GB per month")
    plt.ylabel("Number of users")
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.show()


def plot_plan_comparison(results):
    """
    Bar chart comparing total profit for each plan.
    results: dict from evaluate_plans()
    """
    labels = list(results.keys())
    total_profits = [results[name]["total_profit"] for name in labels]
    avg_profits = [results[name]["avg_profit"] for name in labels]

    x = np.arange(len(labels))
    width = 0.35

    plt.figure(figsize=(10, 6))
    plt.bar(x - width / 2, total_profits, width, label="Total Profit")
    plt.bar(x + width / 2, avg_profits, width, label="Avg Profit per User")

    plt.xticks(x, labels, rotation=15)
    plt.ylabel("Profit")
    plt.title("Profit Comparison Across Plans")
    plt.grid(True, axis="y", linestyle="--", alpha=0.5)
    plt.legend()
    plt.tight_layout()
    plt.show()

def plot_price_curves(plan_name: str, grid_results):
    """
    Plot Profit vs Price and Users vs Price for one plan.

    grid_results = list of dicts:
        [{"price": p, "users": U, "total_profit": P}, ...]
    """
    prices = [r["price"] for r in grid_results]
    profits = [r["total_profit"] for r in grid_results]
    users = [r["users"] for r in grid_results]

    plt.figure(figsize=(12, 5))

    # Profit vs Price
    plt.subplot(1, 2, 1)
    plt.plot(prices, profits, marker="o", linewidth=2)
    plt.title(f"Profit vs Price — {plan_name}")
    plt.xlabel("Price")
    plt.ylabel("Total Profit")
    plt.grid(True, linestyle="--", alpha=0.6)

    # Users vs Price
    plt.subplot(1, 2, 2)
    plt.plot(prices, users, marker="o", linewidth=2)
    plt.title(f"Users vs Price — {plan_name}")
    plt.xlabel("Price")
    plt.ylabel("Active Users")
    plt.grid(True, linestyle="--", alpha=0.6)

    plt.tight_layout()
    plt.show()