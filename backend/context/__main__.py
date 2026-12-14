"""Print the two fixed public retrieval receipts without starting the worker."""

import json

from backend.context import shipping_context

if __name__ == "__main__":
    print(json.dumps([shipping_context(side) for side in ("base", "head")], indent=2))
