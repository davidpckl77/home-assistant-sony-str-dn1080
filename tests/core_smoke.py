"""Exercise real Home Assistant Core with an offline, simulated receiver.

Run with the repository mounted read-only at /project in a network-disabled
Home Assistant 2026.12.2 container, using python -B /project/tests/core_smoke.py.
Only the temporary directory inside the container is used for HA configuration.
"""

import asyncio
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import MappingProxyType
from unittest.mock import patch

from aiohttp.test_utils import make_mocked_request
from aiohttp.web import FileResponse
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.const import STATE_UNAVAILABLE, __version__
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

import test_audio

DOMAIN = "sony_dn1080"
# Synthetic private IPv4 for the flow validator. Receiver.post handles every call.
HOST = "192.168.100.77"
SCRIPT = "sony-dn1080-remote.js"


async def add_entry(hass, data):
    """Submit the real user form and wait for entry and platform setup."""
    flows = hass.config_entries.flow
    form = await flows.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert form["type"] == FlowResultType.FORM and form["step_id"] == "user", form
    result = await flows.async_configure(form["flow_id"], user_input=data)
    assert result["type"] == FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
    return entry


def check_numbers(hass):
    """Check what the dashboard sees, including the two distinct step sizes."""
    numbers = hass.states.async_all("number")
    assert len(numbers) == 8, numbers
    targets = {state.attributes["sony_target"]: state for state in numbers}
    assert {target: float(s.state) for target, s in targets.items()} == {
        "frontBassLevel": 1,
        "frontTrebleLevel": 0,
        "surroundBassLevel": -2,
        "surroundTrebleLevel": 2,
        "frontLLevel": -0.5,
        "frontRLevel": 0.5,
        "surroundLLevel": 1,
        "surroundRLevel": -1,
    }
    for target, state in targets.items():
        assert state.attributes["sony_host"] == HOST
        assert state.attributes["step"] == (1 if target in test_audio.audio.EQ else 0.5)
        assert state.attributes["unit_of_measurement"] == "dB"
        assert state.attributes["sony_power"] == "active"
    return {key: state.entity_id for key, state in targets.items()}


async def exercise_numbers(hass, receiver, ids):
    """Go through the same HA service as the card. All I/O hits the fake Sony."""
    async def set_number(target, value):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": ids[target], "value": value},
            blocking=True,
        )
        await hass.async_block_till_done()

    assert not receiver.writes
    for target in ids:
        original = float(hass.states.get(ids[target]).state)
        step = 1 if target in test_audio.audio.EQ else 0.5
        for value in (original - step, original):
            before = len(receiver.writes)
            await set_number(target, value)
            assert len(receiver.writes) == before + 1
            assert float(hass.states.get(ids[target]).state) == value
        await set_number(target, original)
        assert len(receiver.writes) == before + 1, "Identical value sent again"
    assert check_numbers(hass) == ids
    assert len(receiver.writes) == 16
    receiver.reject = True
    try:
        await set_number("frontBassLevel", 0)
    except HomeAssistantError:
        pass
    else:
        raise AssertionError("Rejected write reported success")
    finally:
        receiver.reject = False
    assert len(receiver.writes) == 17
    assert check_numbers(hass) == ids
    print("PASS All eight simulated controls through number.set_value, restore, no-ops and rejection")


async def exercise(hass, receiver, url):
    entries = hass.config_entries
    modules = hass.data[DATA_EXTRA_MODULE_URL]
    original = modules.urls
    assert url not in original

    card = await add_entry(hass, {})
    assert card.unique_id == "dashboard_only" and not card.data
    assert not receiver.calls and not hass.states.async_all("number")
    assert modules.urls == original | {url}

    # Resolve the module on the real HTTP router entirely in memory.
    app = hass.http.app
    match = await app.router.resolve(make_mocked_request("GET", url, app=app))
    assert match.get("filename") == SCRIPT, match
    request = make_mocked_request("GET", url, app=app, match_info=match)
    response = await match.handler(request)
    assert isinstance(response, FileResponse) and response.status == 200

    eq = await add_entry(hass, {"host": HOST})
    assert eq.unique_id == test_audio.IDENTIFIER and eq.version == 1
    assert eq.data == {"host": HOST}
    ids = check_numbers(hass)
    await exercise_numbers(hass, receiver, ids)
    assert modules.urls == original | {url}
    assert await entries.async_unload(card.entry_id)
    assert modules.urls == original | {url}

    assert await entries.async_unload(eq.entry_id)
    assert modules.urls == original
    assert all(s.state == STATE_UNAVAILABLE for s in hass.states.async_all("number"))
    await entries.async_remove(eq.entry_id)

    # A previously stored v1 entry has a MAC unique ID and only a host in data.
    # Load it directly, without going through the new user form.
    stored = config_entries.ConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=1,
        source=config_entries.SOURCE_USER,
        title="Sony STR-DN1080",
        unique_id=test_audio.IDENTIFIER,
        data={"host": HOST},
        options={},
        discovery_keys=MappingProxyType({}),
        subentries_data=(),
    )
    await entries.async_add(stored)
    await hass.async_block_till_done()
    assert stored.state == config_entries.ConfigEntryState.LOADED, stored.state
    assert modules.urls == original | {url}
    assert check_numbers(hass) == ids
    assert await entries.async_unload(stored.entry_id)
    assert modules.urls == original
    assert len(receiver.writes) == 17, "Loading the stored entry changed the receiver"


async def run(config_dir):
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    try:
        # Bootstrap without starting the HTTP listener.
        assert await bootstrap.async_from_config_dict({"frontend": {}}, hass) is hass
        integration = await loader.async_get_integration(hass, DOMAIN)
        assert not integration.is_built_in and integration.manifest["config_flow"]
        url = f"/{DOMAIN}/{SCRIPT}?v={integration.manifest['version']}"
        component = await integration.async_get_component()
        flow = await integration.async_get_platform("config_flow")
        receiver = test_audio.Receiver()
        with (
            patch.object(test_audio, "HOST", HOST),
            patch.object(component, "async_get_clientsession", return_value=receiver),
            patch.object(flow, "async_get_clientsession", return_value=receiver),
        ):
            await exercise(hass, receiver, url)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so assertions are enabled")
    with TemporaryDirectory() as config:
        path = Path("custom_components") / DOMAIN
        shutil.copytree(Path(__file__).resolve().parents[1] / path, Path(config) / path)
        assert (Path(config) / path / "www" / SCRIPT).stat().st_size > 0
        asyncio.run(run(config))
    print(f"Home Assistant {__version__} passed card-only, EQ, unload and v1 entry checks.")
