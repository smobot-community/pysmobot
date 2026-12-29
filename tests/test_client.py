import json

import aiohttp
import pytest
from aioresponses import aioresponses

from pysmobot import SmobotClient, SmobotConnectionError, SmobotResponseError

HOST = "192.168.1.130"
STATUS_URL = f"http://{HOST}/ajax/smobot"
SETPOINT_URL = f"http://{HOST}/ajax/setgrillset"


@pytest.fixture
async def client():
    async with aiohttp.ClientSession() as session:
        async with SmobotClient(HOST, session=session, timeout=1.0) as c:
            yield c


async def test_get_status_success(client, fixture):
    data = fixture("steady_at_setpoint")
    with aioresponses() as m:
        m.get(STATUS_URL, status=200, body=json.dumps(data))
        status = await client.get_status()
    assert status.grill_f == 217
    assert status.setpoint_f == 225


async def test_get_status_non_200_raises_response_error(client):
    with aioresponses() as m:
        m.get(STATUS_URL, status=500, body="internal error")
        with pytest.raises(SmobotResponseError):
            await client.get_status()


async def test_get_status_invalid_json_raises_response_error(client):
    with aioresponses() as m:
        m.get(STATUS_URL, status=200, body="not json")
        with pytest.raises(SmobotResponseError):
            await client.get_status()


async def test_get_status_missing_keys_raises_response_error(client):
    with aioresponses() as m:
        m.get(STATUS_URL, status=200, body=json.dumps({"grl": 200}))
        with pytest.raises(SmobotResponseError):
            await client.get_status()


async def test_get_status_timeout_raises_connection_error(client):
    with aioresponses() as m:
        m.get(STATUS_URL, exception=TimeoutError())
        with pytest.raises(SmobotConnectionError):
            await client.get_status()


async def test_get_status_connection_refused_raises_connection_error(client):
    with aioresponses() as m:
        m.get(STATUS_URL, exception=aiohttp.ClientConnectionError("refused"))
        with pytest.raises(SmobotConnectionError):
            await client.get_status()


async def test_set_setpoint_sends_form_encoded_body(client):
    with aioresponses() as m:
        m.post(SETPOINT_URL, status=200, body="OK")
        await client.set_setpoint(225)

    requests = m.requests[("POST", aiohttp.client.URL(SETPOINT_URL))]
    assert len(requests) == 1
    sent_kwargs = requests[0].kwargs
    assert sent_kwargs["data"] == {"setpoint": "225"}
    assert "json" not in sent_kwargs


@pytest.mark.parametrize("value", [100, 149, 601, 800, -10])
async def test_set_setpoint_rejects_out_of_range_without_a_request(client, value):
    with aioresponses() as m:
        with pytest.raises(ValueError):
            await client.set_setpoint(value)
    assert len(m.requests) == 0


@pytest.mark.parametrize("value", [151, 222, 227, 599])
async def test_set_setpoint_rejects_non_multiple_of_5_without_a_request(client, value):
    with aioresponses() as m:
        with pytest.raises(ValueError):
            await client.set_setpoint(value)
    assert len(m.requests) == 0


async def test_set_setpoint_respects_custom_range(client):
    with aioresponses() as m:
        with pytest.raises(ValueError):
            await client.set_setpoint(200, min_f=250, max_f=600)
    assert len(m.requests) == 0


async def test_set_setpoint_non_200_raises_response_error(client):
    with aioresponses() as m:
        m.post(SETPOINT_URL, status=500)
        with pytest.raises(SmobotResponseError):
            await client.set_setpoint(225)


@pytest.mark.parametrize("body", ["", "ERROR", "ok", "OK\nextra"])
async def test_set_setpoint_unexpected_body_raises_response_error(client, body):
    with aioresponses() as m:
        m.post(SETPOINT_URL, status=200, body=body)
        with pytest.raises(SmobotResponseError):
            await client.set_setpoint(225)


async def test_set_setpoint_connection_error(client):
    with aioresponses() as m:
        m.post(SETPOINT_URL, exception=aiohttp.ClientConnectionError("refused"))
        with pytest.raises(SmobotConnectionError):
            await client.set_setpoint(225)


async def test_client_never_calls_update_or_wifi_endpoints(client):
    """Guard rail: pysmobot must only ever call the two known endpoints (CLAUDE.md rule 2)."""
    data = {
        "time": "00:00:00", "grl": 200, "fd1": 999, "fd2": 999, "err": 0, "p": 0,
        "i": 0, "d": 0, "dpr": 50, "ld": 1, "set": 225, "ds": 1, "sot": 0,
        "kp": 110, "ki": 50, "kd": 100, "flg": 66,
    }
    with aioresponses() as m:
        m.get(STATUS_URL, status=200, body=json.dumps(data))
        m.post(SETPOINT_URL, status=200, body="OK")
        await client.get_status()
        await client.set_setpoint(225)

    called_paths = {url.path for (_method, url) in m.requests}
    assert called_paths == {"/ajax/smobot", "/ajax/setgrillset"}
