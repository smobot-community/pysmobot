import copy

import pytest

from pysmobot import SmobotResponseError, SmobotStatus


def test_idle_overnight_no_probes(fixture):
    status = SmobotStatus.from_json(fixture("idle_overnight"))
    assert status.grill_f == 155
    assert status.food1_f is None
    assert status.food2_f is None
    assert status.setpoint_f == 255
    assert status.lid_open is False


def test_startup_ramp(fixture):
    status = SmobotStatus.from_json(fixture("startup_ramp"))
    assert status.grill_f == 88
    assert status.setpoint_f == 225
    assert status.damper_pct == 100
    assert status.pid_error == 137


def test_steady_at_setpoint_with_probes(fixture):
    status = SmobotStatus.from_json(fixture("steady_at_setpoint"))
    assert status.grill_f == 217
    assert status.food1_f == 122
    assert status.food2_f == 148
    assert status.pid_error == 8
    assert status.lid_open is False


def test_lid_flagged_open(fixture):
    status = SmobotStatus.from_json(fixture("lid_flagged_open"))
    assert status.lid_open is True
    assert status.damper_pct == 91


def test_missed_lid_open_stays_false(fixture):
    """ld stayed 1 even while the lid was open and the grill temp was falling -

    ld is a hint, not ground truth (notes/api.md: 4 of 7 real openings caught)."""
    data = fixture("missed_lid_open")
    status = SmobotStatus.from_json(data)
    assert status.lid_open is False
    assert data["ld"] == 1


def test_probes_appear(fixture):
    status = SmobotStatus.from_json(fixture("probes_appear"))
    assert status.food1_f == 43
    assert status.food2_f == 41


def test_probe_moved_setpoint_250(fixture):
    status = SmobotStatus.from_json(fixture("probe_moved"))
    assert status.setpoint_f == 250
    assert status.food1_f == 169
    assert status.food2_f == 160


def test_probes_removed_back_to_999(fixture):
    status = SmobotStatus.from_json(fixture("probes_removed"))
    assert status.setpoint_f == 280
    assert status.food1_f is None
    assert status.food2_f is None


def test_grill_probe_unplugged(fixture):
    status = SmobotStatus.from_json(fixture("grill_probe_unplugged"))
    assert status.grill_f is None
    assert status.controlling is True
    assert status.damper_fault is False


def test_damper_unplugged_halts_control(fixture):
    status = SmobotStatus.from_json(fixture("damper_unplugged"))
    assert status.controlling is False
    assert status.damper_fault is True
    assert status.damper_pct == 0
    assert status.pid_error == -774


def test_damper_restored_clears_fault(fixture):
    status = SmobotStatus.from_json(fixture("damper_restored"))
    assert status.controlling is True
    assert status.damper_fault is False
    assert status.damper_pct == 35


def test_manual_mode_not_controlling(fixture):
    """In manual mode `ds` drops to 0 but `dpr` keeps the last auto value, not 999."""
    status = SmobotStatus.from_json(fixture("manual_mode"))
    assert status.controlling is False
    assert status.damper_fault is False
    assert status.damper_pct == 22


def test_after_reboot_pid_and_damper_are_none(fixture):
    status = SmobotStatus.from_json(fixture("after_reboot"))
    assert status.controlling is False
    assert status.damper_pct is None
    assert status.pid_error is None
    assert status.pid_p is None
    assert status.pid_i is None
    assert status.pid_d is None
    # grill/food readings are unaffected by the reboot sentinel on PID/damper fields
    assert status.grill_f == 215


def test_lid_stuck_open_despite_closed_lid(fixture):
    """ld=2 can stick for hours with the lid actually closed and the damper controlling
    normally - lid_open is a hint, never ground truth."""
    status = SmobotStatus.from_json(fixture("lid_stuck_closed"))
    assert status.lid_open is True
    assert status.controlling is True
    assert status.damper_pct == 38


def test_frozen_center_plateau_still_decodes(fixture):
    status = SmobotStatus.from_json(fixture("frozen_center_plateau"))
    assert status.food1_f == 31
    assert status.food2_f == 29
    assert status.controlling is True
    assert status.lid_open is False


def test_raw_passthrough_preserves_undecoded_fields(fixture):
    data = fixture("steady_at_setpoint")
    status = SmobotStatus.from_json(data)
    assert status.flg == data["flg"]
    assert status.ds == data["ds"]
    assert status.sot == data["sot"]
    assert status.raw == data


def test_raw_passthrough_keeps_unknown_future_fields(fixture):
    data = fixture("steady_at_setpoint")
    data["new_sensor"] = 42
    status = SmobotStatus.from_json(data)
    assert status.raw["new_sensor"] == 42


@pytest.mark.parametrize("ld_value", [0, 3, -1])
def test_lid_open_is_none_for_unrecognized_ld(fixture, ld_value):
    data = fixture("steady_at_setpoint")
    data["ld"] = ld_value
    status = SmobotStatus.from_json(data)
    assert status.lid_open is None


def test_top_level_not_a_dict_raises():
    with pytest.raises(SmobotResponseError):
        SmobotStatus.from_json([1, 2, 3])


def test_missing_key_raises(fixture):
    data = fixture("steady_at_setpoint")
    del data["grl"]
    with pytest.raises(SmobotResponseError, match="grl"):
        SmobotStatus.from_json(data)


@pytest.mark.parametrize("key", ["grl", "set", "ld", "flg"])
def test_string_instead_of_int_raises(fixture, key):
    data = fixture("steady_at_setpoint")
    data[key] = "not a number"
    with pytest.raises(SmobotResponseError, match=key):
        SmobotStatus.from_json(data)


def test_missing_time_raises(fixture):
    data = fixture("steady_at_setpoint")
    del data["time"]
    with pytest.raises(SmobotResponseError, match="time"):
        SmobotStatus.from_json(data)


def test_non_str_time_raises(fixture):
    data = fixture("steady_at_setpoint")
    data["time"] = 0
    with pytest.raises(SmobotResponseError, match="time"):
        SmobotStatus.from_json(data)


def test_from_json_does_not_mutate_input(fixture):
    data = fixture("steady_at_setpoint")
    original = copy.deepcopy(data)
    SmobotStatus.from_json(data)
    assert data == original
