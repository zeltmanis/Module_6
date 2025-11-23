from config import Config
from user_simulator import generate_users
from analyzer import evaluate_plans
from visualization import (
    plot_usage_histogram,
    plot_plan_comparison,
    plot_price_curves,
)
from price_optimizer import evaluate_price_grid_all_plans
import csv


def save_summary_to_csv(results, filename="plan_summary.csv"):
    """Save a clean, readable CSV with formatted numbers."""

    fieldnames = [
        "Plan",
        "Total Revenue",
        "Total Profit",
        "Avg Revenue/User",
        "Avg Profit/User",
        "Revenue Variance",
        "Profit Variance",
        "Price/GB Mean",
        "Price/GB StdDev",
    ]

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fieldnames)

        for plan_name, r in results.items():
            writer.writerow([
                plan_name,
                f"{r['total_revenue']:,.2f}",
                f"{r['total_profit']:,.2f}",
                f"{r['avg_revenue']:.2f}",
                f"{r['avg_profit']:.2f}",
                f"{r['revenue_variance']:.2f}",
                f"{r['profit_variance']:.2f}",
                f"{r['price_per_gb_mean']:.2f}",
                f"{r['price_per_gb_std']:.2f}",
            ])

    print(f"Readable summary saved to {filename}")


def main():
    # 1. Load config
    cfg = Config("config.json")
    cfg.summary()
    params = cfg.all()

    # 2. Generate users (usage in GB)
    num_users = int(params["num_users"])
    avg_usage = float(params["avg_usage"])
    users = generate_users(num_users=num_users, avg_usage_gb=avg_usage)

    # 3. Evaluate all 4 plans at their current prices
    results = evaluate_plans(users, params)

    # 4. Print summary
    print("\n=== PLAN SUMMARY (CURRENT PRICES) ===")
    for name, r in results.items():
        print(f"\n{name}")
        print(f"  Total Revenue:           {r['total_revenue']:.2f}")
        print(f"  Total Profit:            {r['total_profit']:.2f}")
        print(f"  Avg Revenue per User:    {r['avg_revenue']:.2f}")
        print(f"  Avg Profit per User:     {r['avg_profit']:.2f}")
        print(f"  Revenue Variance:        {r['revenue_variance']:.2f}")
        print(f"  Profit Variance:         {r['profit_variance']:.2f}")
        print(f"  Fairness (price/GB std): {r['price_per_gb_std']:.2f}")

    print("\n---------------------------\n")

    # 5. Save to CSV
    save_summary_to_csv(results)

    # 6. Visualize basic results
    plot_usage_histogram(users)
    plot_plan_comparison(results)

    # 7. PRICE OPTIMIZATION WITH ELASTICITY
    print("\n=== PRICE OPTIMIZATION (WITH ELASTICITY) ===")

    base_users = num_users  # starting point for demand curve
    all_price_results = evaluate_price_grid_all_plans(params, base_users=base_users)

    for plan_name, res in all_price_results.items():
        best_profit = res["best_profit"]
        best_users = res["best_users"]
        grid = res["grid"]
        base_price = res["base_price"]

        print(f"\n{plan_name}")
        print(f"  Base Price:              {base_price:.2f}")
        print(f"  Best Price (Profit):     {best_profit['price']:.2f} "
              f"-> Profit {best_profit['total_profit']:.2f}, Users {best_profit['users']}")
        print(f"  Best Price (Users):      {best_users['price']:.2f} "
              f"-> Users {best_users['users']}, Profit {best_users['total_profit']:.2f}")

        # Graphs: Profit vs Price & Users vs Price
        plot_price_curves(plan_name, grid)


if __name__ == "__main__":
    main()
