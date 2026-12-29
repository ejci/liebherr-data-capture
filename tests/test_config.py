import pytest

from liebherr_capture import config

ENV = {
    "LIEBHERR_API_KEY": "k",
    "INFLUX_URL": "u", "INFLUX_TOKEN": "t", "INFLUX_ORG": "o", "INFLUX_BUCKET": "b",
}


def test_load():
    assert config.load(ENV).poll_interval_s == 60


def test_dry_run_needs_no_influx():
    assert config.load({"LIEBHERR_API_KEY": "k", "LIEBHERR_DRY_RUN": "true"}).dry_run


@pytest.mark.parametrize("change", [
    {"LIEBHERR_API_KEY": ""},
    {"LIEBHERR_POLL_INTERVAL": "1000"},
    {"LIEBHERR_POLL_INTERVAL": "soon"},
    {"INFLUX_TOKEN": ""},
])
def test_rejects(change):
    with pytest.raises(config.ConfigError):
        config.load({**ENV, **change})
