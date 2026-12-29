from liebherr_capture.api import ApiError
from liebherr_capture.app import Collector

DEVICES = [{"deviceId": "12.345", "nickname": "a", "deviceType": "fridge"},
           {"deviceId": "67.890", "nickname": "b", "deviceType": "freezer"}]
CONTROLS = [{"name": "temperature", "zoneId": 0, "value": 5}]


class FakeClient:
    def __init__(self, error=None, list_error=None):
        self.error, self.list_error, self.calls = error, list_error, []

    def devices(self):
        if self.list_error:
            raise self.list_error
        return DEVICES

    def controls(self, device_id):
        self.calls.append(device_id)
        if self.error and device_id == "12.345":
            raise self.error
        return CONTROLS


class Writer:
    def __init__(self):
        self.points, self.errors = [], []

    def write(self, points):
        self.points += [p.to_line_protocol() for p in points]

    def error(self, context, message):
        self.errors.append(message)


def test_writes_without_serial_numbers():
    writer = Writer()
    assert Collector(FakeClient(), writer, 60).poll() == 60
    assert writer.points[0] == "liebherr_appliances,compartment=fridge,device=a,model_name=a,type=fridge,zone=0 current=5"
    assert writer.points[1] == "liebherr_status,device=a,model_name=a,type=fridge reachable=true"
    assert "12.345" not in "".join(writer.points)


def test_offline_appliance_is_recorded_once_and_others_still_read():
    writer = Writer()
    collector = Collector(FakeClient(ApiError("HTTP 404: offline", 404)), writer, 60)
    collector.poll()
    collector.poll()
    assert writer.errors == ["HTTP 404: offline"]
    assert "liebherr_status,device=a,model_name=a,type=fridge reachable=false" in writer.points
    assert "liebherr_status,device=b,model_name=b,type=freezer reachable=true" in writer.points


def test_rate_limit_stops_the_round_and_backs_off():
    client = FakeClient(ApiError("HTTP 429", 429, retry_after=900))
    assert Collector(client, Writer(), 60).poll() == 900
    assert client.calls == ["12.345"]


def test_bad_key_backs_off():
    client = FakeClient(list_error=ApiError("HTTP 401", 401))
    assert Collector(client, Writer(), 60).poll() == 600
    assert client.calls == []


def test_failed_appliance_is_retried_three_times_then_waits():
    client = FakeClient(ApiError("cannot reach"))
    collector = Collector(client, Writer(), 3600)
    assert [collector.poll() for _ in range(4)] == [60, 60, 60, 3600]
    # Only the first round reads the healthy appliance.
    assert client.calls == ["12.345", "67.890", "12.345", "12.345", "12.345"]
    # The next window starts over, with every appliance.
    assert collector.poll() == 60
    assert client.calls[-2:] == ["12.345", "67.890"]


def test_successful_retry_returns_to_the_interval():
    client = FakeClient(ApiError("cannot reach"))
    collector = Collector(client, Writer(), 3600)
    assert collector.poll() == 60
    client.error = None
    assert collector.poll() == 3600


def test_unlisted_appliances_are_retried():
    collector = Collector(FakeClient(list_error=ApiError("cannot reach")), Writer(), 3600)
    assert [collector.poll() for _ in range(4)] == [60, 60, 60, 3600]


def test_rate_limit_waits_one_hourly_window():
    client = FakeClient(ApiError("HTTP 429", 429))
    assert Collector(client, Writer(), 3600).poll() == 3600
