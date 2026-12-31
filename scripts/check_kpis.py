import json

from atlas.analytics.kpis import get_snapshot
from atlas.data.load import load_order_facts

if __name__ == "__main__":
    print(json.dumps(get_snapshot(load_order_facts(), 30), indent=2, default=str))
