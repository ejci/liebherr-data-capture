"""Map an appliance's controls onto the stored layout.

Only what is named here is stored. A row is (tags, fields). Each zone gets a
row, and the appliance as a whole gets one without a zone tag.
"""
import math

TOGGLES = ("superfrost", "supercool", "partymode", "nightmode")
MODES = {
    "icemaker": ("iceMakerMode", "icemaker_mode"),
    "hydrobreeze": ("currentMode", "hydrobreeze_mode"),
    "biofreshplus": ("currentMode", "biofreshplus_mode"),
}


def _number(value):
    """Always a float, so that InfluxDB never sees the field type change."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _text(value):
    return value.lower() if isinstance(value, str) else None


def _fields(control: dict) -> dict:
    name, value = control.get("name"), control.get("value")
    if name == "temperature":
        unit = control.get("unit")
        return {
            "current": _number(value),
            "desired": _number(control.get("target")),
            "min": _number(control.get("min")),
            "max": _number(control.get("max")),
            "unit": unit if isinstance(unit, str) else None,
        }
    if name in TOGGLES:
        return {name: value if isinstance(value, bool) else None}
    if name in MODES:
        key, field = MODES[name]
        return {field: _text(control.get(key))}
    if name == "autodoor":
        state = _text(value)
        return {
            "door_state": state,
            "open": {"open": True, "moving": True, "closed": False}.get(state),
        }
    if name == "presentationlight":
        return {"light_level": _number(value), "light_max": _number(control.get("max"))}
    return {}


def _compartment(kind, temperature) -> str:
    """What a zone is for. The API only says where it is, so a zone that cannot
    be set above freezing is taken to be a freezer."""
    top = _number(temperature.get("max"))
    if top is not None and top <= (32 if temperature.get("unit") == "°F" else 0):
        return "freezer"
    if kind in ("wine", "freezer"):
        return kind
    return "fridge" if top is not None or kind == "fridge" else ""


def rows(controls: list, kind: str) -> list:
    zones, positions, temperatures = {}, {}, {}
    for control in controls:
        if not isinstance(control, dict):
            continue
        zone = control.get("zoneId")
        zone = "" if zone is None else str(zone)
        if zone and control.get("zonePosition"):
            positions[zone] = str(control["zonePosition"]).lower()
        if zone and control.get("name") == "temperature":
            temperatures[zone] = control
        fields = {k: v for k, v in _fields(control).items() if v is not None and v != ""}
        if fields:
            zones.setdefault(zone, {}).update(fields)
    out = []
    for zone, fields in sorted(zones.items()):
        tags = {"zone": zone} if zone else {}
        compartment = _compartment(kind, temperatures.get(zone, {})) if zone else ""
        if compartment:
            tags["compartment"] = compartment
        if zone in positions:
            tags["position"] = positions[zone]
        out.append((tags, fields))
    return out


def named(devices: list) -> list:
    """[(name, type, id, model_name)]. The name is the nickname from the app, else the
    model. model_name is the name followed by the model, as in miele-data-capture.
    Appliances sharing a name get a number, in serial-number order."""
    seen, out = {}, []
    for device in sorted(devices, key=lambda d: str(d["deviceId"])):
        kind = str(device.get("deviceType") or "unknown").lower()
        base = device.get("nickname") or device.get("deviceName") or kind
        seen[base] = seen.get(base, 0) + 1
        name = base if seen[base] == 1 else f"{base} {seen[base]}"
        model = device.get("deviceName")
        model_name = f"{name} {model}" if model and model != base else name
        out.append((name, kind, device["deviceId"], model_name))
    return out
