import pytest
from pytest_mock import MockerFixture

from custom_components.ef_ble.eflib.devices import (
    stream_microinverter,
    stream_microinverter_us,
)
from custom_components.ef_ble.eflib.packet import Packet
from custom_components.ef_ble.eflib.pb import bk_series_pb2


@pytest.fixture
def device(mocker: MockerFixture):
    ble_dev = mocker.Mock()
    ble_dev.address = "AA:BB:CC:DD:EE:FF"
    adv_data = mocker.MagicMock()
    device = stream_microinverter_us.Device(ble_dev, adv_data, "N011XXXXXXXXX388")
    device._conn = mocker.AsyncMock()
    return device


def _display_property_packet(**fields) -> Packet:
    payload = bk_series_pb2.DisplayPropertyUpload(**fields).SerializeToString()
    return Packet(0x02, 0x21, 0xFE, 0x15, payload, 0x01, 0x01, 0x03)


@pytest.mark.parametrize(
    ("serial", "expected"),
    [
        (b"N011XXXXXXXXX388", True),
        (b"BK01XXXXXXXXX001", False),
        (b"BK02XXXXXXXXX001", False),
    ],
)
def test_us_variant_claims_only_its_own_serial_prefix(serial, expected):
    assert stream_microinverter_us.Device.check(serial) is expected


@pytest.mark.parametrize("serial", [b"BK01XXXXXXXXX001", b"BK02XXXXXXXXX001"])
def test_two_input_microinverter_still_claims_the_original_prefixes(serial):
    assert stream_microinverter.Device.check(serial) is True


def test_two_input_microinverter_no_longer_claims_the_us_prefix():
    assert stream_microinverter.Device.check(b"N011XXXXXXXXX388") is False


def test_two_input_microinverter_does_not_gain_the_extra_inputs():
    """The extra inputs must not leak onto a model that only has two of them"""
    for name in ("pv_power_2_3", "pv_voltage_2_3", "pv_current_2_3", "pv_power_4"):
        assert not hasattr(stream_microinverter.Device, name)


async def test_reports_the_shared_second_and_third_sockets_as_one_input(device):
    """
    Sockets 2 and 3 share one MPPT stage, which reports through the third socket

    Values follow a capture with panels on the shared input and the fourth: the second
    socket's voltage mirrors the third's and its current is noise, while the third
    carries the pair.
    """
    packet = _display_property_packet(
        pow_get_pv=0.0,
        plug_in_info_pv_vol=0.1,
        plug_in_info_pv_amp=0.0,
        pow_get_pv2=0.56,
        plug_in_info_pv2_vol=28.9,
        plug_in_info_pv2_amp=0.02,
        pow_get_pv3=204.56,
        plug_in_info_pv3_vol=28.9,
        plug_in_info_pv3_amp=7.08,
        pow_get_pv4=100.35,
        plug_in_info_pv4_vol=29.1,
        plug_in_info_pv4_amp=3.45,
    )

    assert await device.data_parse(packet)

    assert device.pv_power_1 == 0.0
    assert device.pv_power_2_3 == 204.56
    assert device.pv_voltage_2_3 == 28.9
    assert device.pv_current_2_3 == 7.08
    assert device.pv_power_4 == 100.35
    assert device.pv_voltage_4 == 29.1
    assert device.pv_current_4 == 3.45


@pytest.mark.parametrize(
    "name",
    [
        f"{kind}_{n}"
        for kind in ("pv_power", "pv_voltage", "pv_current")
        for n in (2, 3)
    ],
)
def test_does_not_expose_the_shared_sockets_separately(name):
    assert not hasattr(stream_microinverter_us.Device, name)


async def test_reads_internal_temperature_from_undeclared_field(device):
    """Field 371 is not in the proto; this payload is a real US unit's display upload"""
    payload = bytes.fromhex("cd16713da64098171ae5175c8ff441ed17560e2d3ec820b009")

    assert await device.data_parse(
        Packet(0x02, 0x21, 0xFE, 0x15, payload, 0x01, 0x01, 0x03)
    )

    assert device.internal_temperature == 26
    assert device.pv_power_1 == 5.2
