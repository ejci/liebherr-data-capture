"""Read-only client for the Liebherr SmartDevice Home API (GET requests only)."""
from urllib.parse import quote

import requests

BASE_URL = "https://home-api.smartdevice.liebherr.com/v1"
# The service sometimes never answers a request, while the next one on a new
# connection is answered at once.
ATTEMPTS = 3


class ApiError(Exception):
    """Messages never hold the URL: it contains the appliance serial number."""

    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _seconds(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class Client:
    def __init__(self, api_key, session=None):
        self._session = session or requests.Session()
        self._session.headers["api-key"] = api_key

    def devices(self) -> list:
        return self._get("devices")

    def controls(self, device_id) -> list:
        return self._get(f"devices/{quote(str(device_id), safe='')}/controls")

    def _request(self, path):
        for attempt in range(1, ATTEMPTS + 1):
            try:
                # No redirects: requests would send the api-key header along.
                return self._session.get(
                    f"{BASE_URL}/{path}", timeout=10, allow_redirects=False
                )
            except requests.RequestException as err:
                if attempt == ATTEMPTS or not isinstance(err, requests.Timeout):
                    raise ApiError(
                        f"cannot reach the Liebherr API ({type(err).__name__})"
                    ) from None

    def _get(self, path) -> list:
        response = self._request(path)
        status = response.status_code
        if status == 204:
            return []
        if status != 200:
            try:
                detail = response.json()["message"]
            except (ValueError, KeyError, TypeError):
                detail = response.reason
            raise ApiError(
                f"HTTP {status}: {detail}", status, _seconds(response.headers.get("Retry-After"))
            )
        try:
            body = response.json()
        except ValueError:
            raise ApiError("response is not JSON", status) from None
        if not isinstance(body, list):
            raise ApiError("response is not a list", status)
        return body
