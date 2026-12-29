import pytest

from liebherr_capture.points import named, rows

CONTROLS = [
    {"name": "temperature", "type": "TemperatureControl", "zoneId": 0, "zonePosition": "top",
     "value": 5, "target": 4, "min": 2, "max": 8, "unit": "°C"},
    {"name": "temperature", "type": "TemperatureControl", "zoneId": 1, "value": None,
     "target": -18, "unit": "°C"},
    {"name": "superfrost", "type": "ToggleControl", "zoneId": 1, "zonePosition": "bottom",
     "value": False},
    {"name": "icemaker", "type": "IceMakerControl", "zoneId": 1, "iceMakerMode": "MAX_ICE"},
    {"name": "autodoor", "type": "AutoDoorControl", "zoneId": 0, "value": "closed"},
    {"name": "partymode", "type": "ToggleControl", "value": True},
    {"name": "somethingnew", "type": "NewControl", "value": 1},
]


def test_rows():
    assert rows(CONTROLS, "combi") == [
        ({}, {"partymode": True}),
        ({"zone": "0", "compartment": "fridge", "position": "top"}, {
            "current": 5.0, "desired": 4.0, "min": 2.0, "max": 8.0, "unit": "°C",
            "door_state": "closed", "open": False}),
        ({"zone": "1", "position": "bottom"}, {
            "desired": -18.0, "unit": "°C", "superfrost": False, "icemaker_mode": "max_ice"}),
    ]


def test_named():
    devices = [
        {"deviceId": "2", "nickname": "Kitchen", "deviceName": "CBNd 57", "deviceType": "COMBI"},
        {"deviceId": "1", "nickname": "Kitchen", "deviceType": "fridge"},
        {"deviceId": "3", "nickname": None, "deviceName": "CNsdd 5753", "deviceType": "combi"},
    ]
    assert named(devices) == [
        ("Kitchen", "fridge", "1", "Kitchen"), ("Kitchen 2", "combi", "2", "Kitchen 2 CBNd 57"),
        ("CNsdd 5753", "combi", "3", "CNsdd 5753")]


@pytest.mark.parametrize("kind, top, unit, expected", [
    ("combi", 9, "°C", "fridge"),
    ("combi", -15, "°C", "freezer"),
    ("combi", 5, "°F", "freezer"),
    ("wine", 20, "°C", "wine"),
])
def test_compartment(kind, top, unit, expected):
    control = {"name": "temperature", "zoneId": 0, "value": 1, "max": top, "unit": unit}
    assert rows([control], kind)[0][0]["compartment"] == expected
