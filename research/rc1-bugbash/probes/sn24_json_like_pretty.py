import json

config = {"name": "app", "version": 3, "features": ["a", "b"], "debug": False}
print(json.dumps(config, indent=2, sort_keys=True))
