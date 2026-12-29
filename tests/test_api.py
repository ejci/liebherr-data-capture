import pytest
import requests

from liebherr_capture.api import ApiError, Client


class Response:
    def __init__(self, status, body, headers=None):
        self.status_code, self.body, self.headers, self.reason = status, body, headers or {}, "x"

    def json(self):
        return self.body


class Session:
    def __init__(self, response):
        self.headers, self.response = {}, response

    def get(self, url, **kwargs):
        self.url, self.kwargs = url, kwargs
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_sends_key_and_follows_no_redirect():
    session = Session(Response(200, []))
    Client("k", session).controls("12.345/6")
    assert session.headers == {"api-key": "k"}
    assert session.url.endswith("/v1/devices/12.345%2F6/controls")
    assert session.kwargs["allow_redirects"] is False


def test_rate_limit():
    session = Session(Response(429, {"message": "slow down"}, {"Retry-After": "120"}))
    with pytest.raises(ApiError) as caught:
        Client("k", session).devices()
    assert (caught.value.status, caught.value.retry_after) == (429, 120)
    assert str(caught.value) == "HTTP 429: slow down"


def test_network_error_hides_url():
    session = Session(requests.ConnectionError("https://host/devices/12.345"))
    with pytest.raises(ApiError) as caught:
        Client("k", session).controls("12.345")
    assert "12.345" not in str(caught.value)


class Hanging(Session):
    def __init__(self, hangs):
        super().__init__(Response(200, []))
        self.hangs, self.calls = hangs, 0

    def get(self, url, **kwargs):
        self.calls += 1
        if self.calls <= self.hangs:
            raise requests.ReadTimeout()
        return self.response


def test_hung_request_is_retried():
    session = Hanging(2)
    assert Client("k", session).devices() == []
    assert session.calls == 3


def test_gives_up_after_three_hangs():
    session = Hanging(9)
    with pytest.raises(ApiError, match="ReadTimeout"):
        Client("k", session).devices()
    assert session.calls == 3
