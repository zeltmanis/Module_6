import numpy as np


def generate_users(num_users: int, avg_usage_gb: float):
    """
    Generate synthetic users with Poisson-distributed storage usage (in GB).

    Returns a list of dicts:
        [{"id": 1, "usage_gb": 12}, ...]
    """
    usages = np.random.poisson(lam=avg_usage_gb, size=num_users)
    users = [{"id": i + 1, "usage_gb": int(max(u, 0))} for i, u in enumerate(usages)]
    return users
