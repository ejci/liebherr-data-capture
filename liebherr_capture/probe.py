"""Print what the API returns for this account, without serial numbers."""
import json

from .api import ApiError, Client


def probe(api_key) -> int:
    client = Client(api_key)
    try:
        devices = client.devices()
    except ApiError as err:
        print(f"could not list appliances: {err}")
        return 1
    if not devices:
        print("no connected appliances")
    for device in devices:
        shown = {k: v for k, v in device.items() if k not in ("deviceId", "imageUrl")}
        print(json.dumps(shown, indent=2, ensure_ascii=False))
        try:
            print(json.dumps(client.controls(device["deviceId"]), indent=2, ensure_ascii=False))
        except ApiError as err:
            print(f"could not read controls: {err}")
    return 0
