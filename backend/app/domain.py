GROUPS = {
    "billing": {
        "redis_name": "billing_team",
        "label": "Billing team",
        "workers": ["worker-1", "worker-2"],
    },
    "fraud": {
        "redis_name": "fraud_detection",
        "label": "Fraud detection",
        "workers": ["worker-3"],
    },
}

AMOUNTS = [420, 750, 1200, 2200, 3400, 5000, 8900, 15000]
CURRENCIES = ["RUB", "RUB", "RUB", "USD", "EUR"]
MERCHANTS = ["market", "travel", "coffee", "cloud", "tickets"]

WORKER_KEY = "payments:workers"
META_KEY = "payments:meta"
LOG_KEY = "payments:ops"
MAX_LOG = 80
