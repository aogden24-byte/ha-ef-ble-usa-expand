from google.protobuf import unknown_fields

from ..pb import bk_series_pb2
from ..props import Field, pb_field
from ..props.transforms import pround
from . import stream_microinverter

pb = stream_microinverter.pb


class Device(stream_microinverter.MicroinverterBase):
    """
    STREAM Microinverter (US)

    A separate SKU from the `BK01`/`BK02` microinverter rather than a regional relabel,
    with four PV sockets but only three MPPT stages. Sockets 2 and 3 are wired in
    parallel onto one stage, so the device reports a single input for both of them.

    The firmware still sends the second socket's own fields, but they carry no separate
    measurement: its voltage always equals the third socket's, and its current stays
    below 0.05 A while the third socket carries the whole pair. The combined
    input is therefore read from the third socket's fields, and the second socket's are
    not exposed.
    """

    SN_PREFIX = (b"N011",)

    pv_power_2_3 = pb_field(pb.pow_get_pv3, pround(2))
    pv_voltage_2_3 = pb_field(pb.plug_in_info_pv3_vol, pround(1))
    pv_current_2_3 = pb_field(pb.plug_in_info_pv3_amp, pround(2))

    pv_power_4 = pb_field(pb.pow_get_pv4, pround(2))
    pv_voltage_4 = pb_field(pb.plug_in_info_pv4_vol, pround(1))
    pv_current_4 = pb_field(pb.plug_in_info_pv4_amp, pround(2))

    # Undeclared field 371 of `DisplayPropertyUpload`: a whole-degree reading that
    # tracks the unit's internal temperature (the firmware derates above ~120 C).
    internal_temperature = Field[int]()

    def _parse_unmapped_display_fields(self, payload: bytes) -> None:
        message = bk_series_pb2.DisplayPropertyUpload.FromString(payload)
        for field in unknown_fields.UnknownFieldSet(message):
            if field.field_number == 371:
                self.internal_temperature = field.data
