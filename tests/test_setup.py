"""Offline lifecycle tests against a small stand-in for Home Assistant Core."""

import asyncio
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "sony_dn1080"
HOST = "192.0.2.45"
DEVICE_ID = "00005e005301"


class FlowAbort(Exception):
    """Represent an abort raised by Home Assistant's config flow helpers."""


class Flow:
    """Implement the subset of the flow interface used by the integration."""

    def __init_subclass__(cls, *, domain):
        cls.domain = domain

    def __init__(self, hass, entry=None):
        self.hass = hass
        self.entry = entry

    def _get_reconfigure_entry(self):
        return self.entry

    def add_suggested_values_to_schema(self, schema, values):
        return schema

    def async_show_form(self, **kwargs):
        return kwargs

    async def async_set_unique_id(self, value):
        self.unique_id = value

    def _abort_if_unique_id_configured(self):
        if self.unique_id in self.hass.configured:
            raise FlowAbort("already_configured")

    def _abort_if_unique_id_mismatch(self):
        if self.unique_id != self.entry.unique_id:
            raise FlowAbort("unique_id_mismatch")

    def _async_abort_entries_match(self, data):
        if any(other is not self.entry and data == other.data
               for other in self.hass.configured.values()):
            raise FlowAbort("already_configured")

    def async_create_entry(self, *, title, data):
        entry = SimpleNamespace(
            title=title, data=data, unique_id=self.unique_id,
            entry_id=f"entry-{len(self.hass.configured)}",
        )
        self.hass.configured[self.unique_id] = entry
        return entry

    def async_update_reload_and_abort(self, entry, *, data_updates):
        entry.data.update(data_updates)
        return "reconfigure_successful"

    def async_abort(self, *, reason):
        return reason


class Coordinator:
    def __class_getitem__(cls, _):
        return cls

    def __init__(self, *args, **kwargs):
        pass

    async def async_config_entry_first_refresh(self):
        await self._async_setup()
        self.data = await self._async_update_data()


class UpdateFailed(Exception):
    """Stand-in for exceptions handled by Core's first refresh."""


def import_integration():
    """Substitute imported APIs while importing the real setup and flow modules."""
    fake = SimpleNamespace
    modules = {
        "probatio": fake(Schema=dict, Required=lambda k: k, Optional=lambda k: k),
        "aiohttp": fake(ClientError=ConnectionError),
        "homeassistant": fake(),
        "homeassistant.components": fake(),
        "homeassistant.components.frontend": fake(
            add_extra_js_url=lambda h, u: h.modules.add(u),
            remove_extra_js_url=lambda h, u: h.modules.remove(u),
        ),
        "homeassistant.components.http": fake(StaticPathConfig=lambda *args: args),
        "homeassistant.config_entries": fake(
            ConfigEntry=dict, ConfigFlow=Flow, ConfigFlowResult=dict,
        ),
        "homeassistant.const": fake(CONF_HOST="host", Platform=fake(NUMBER="number")),
        "homeassistant.core": fake(HomeAssistant=object),
        "homeassistant.exceptions": fake(HomeAssistantError=RuntimeError),
        "homeassistant.helpers": fake(
            config_validation=fake(config_entry_only_config_schema=lambda k: k),
        ),
        "homeassistant.helpers.aiohttp_client": fake(
            async_get_clientsession=lambda h: h.session(),
        ),
        "homeassistant.helpers.typing": fake(ConfigType=dict),
        "homeassistant.helpers.update_coordinator": fake(
            DataUpdateCoordinator=Coordinator, UpdateFailed=UpdateFailed,
        ),
    }
    with patch.dict(sys.modules, modules):
        name = "_test_sony_remote"
        spec = importlib.util.spec_from_file_location(name, COMPONENT / "__init__.py")
        package = importlib.util.module_from_spec(spec)
        sys.modules[name] = package
        spec.loader.exec_module(package)
        flow_module = importlib.import_module(f"{name}.config_flow")
    return package, flow_module


integration, config_flow = import_integration()


class SetupTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = SimpleNamespace(
            data={}, configured={}, modules=set(), session=Mock(),
            http=SimpleNamespace(async_register_static_paths=AsyncMock()),
            config_entries=SimpleNamespace(
                async_forward_entry_setups=AsyncMock(),
                async_unload_platforms=AsyncMock(return_value=True),
            ),
        )
        self.receiver = SimpleNamespace(
            identify=AsyncMock(return_value=DEVICE_ID), read=AsyncMock(),
            set_level=AsyncMock(),
        )
        self.enterContext(patch.object(
            integration.audio, "PRIVATE_NETWORKS", (integration.audio.IPv4Network("192.0.2.0/24"),)
        ))
        for module in (integration, config_flow):
            self.enterContext(patch.object(module, "SonyAudio", return_value=self.receiver))
        self.assertTrue(await integration.async_setup(self.hass, {}))

    def flow(self, entry=None):
        return config_flow.SonyFlow(self.hass, entry)

    async def load(self, entry):
        self.assertTrue(await integration.async_setup_entry(self.hass, entry))
        self.assertEqual(self.hass.modules, {integration.SCRIPT_URL})

    async def unload(self, entry):
        self.assertTrue(await integration.async_unload_entry(self.hass, entry))

    async def test_manifest_and_bundled_resource(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], integration.VERSION)
        self.assertEqual(manifest["name"], integration.NAME)
        self.assertEqual(manifest["domain"], config_flow.SonyFlow.domain)
        self.assertEqual(set(manifest["dependencies"]), {"http", "frontend"})
        self.assertTrue(manifest["codeowners"])
        self.assertEqual(
            integration.SCRIPT_URL,
            f"/{manifest['domain']}/sony-dn1080-remote.js?v={manifest['version']}",
        )
        self.assertTrue((COMPONENT / "www" / "sony-dn1080-remote.js").is_file())
        self.hass.http.async_register_static_paths.assert_awaited_once_with(
            [(f"/{manifest['domain']}", str(COMPONENT / "www"), False)]
        )
        self.assertEqual(self.hass.modules, set())

    async def test_dashboard_only_requires_no_receiver(self):
        form = await self.flow().async_step_user()
        self.assertEqual(form["step_id"], "user")
        entry = await self.flow().async_step_user({})
        self.assertEqual(entry.data, {})
        self.assertEqual(await self.flow(entry).async_step_reconfigure(), "dashboard_only")
        for blank in ("", "   "):
            with self.assertRaisesRegex(FlowAbort, "already_configured"):
                await self.flow().async_step_user({"host": blank})
        await self.load(entry)
        await self.unload(entry)
        self.assertFalse(self.hass.modules)
        self.hass.session.assert_not_called()
        self.hass.config_entries.async_forward_entry_setups.assert_not_awaited()
        self.hass.config_entries.async_unload_platforms.assert_not_awaited()

    async def test_receiver_setup_and_reconfigure(self):
        entry = await self.flow().async_step_user({"host": f" {HOST} "})
        self.assertEqual(entry.data, {"host": HOST})
        self.assertEqual(entry.unique_id, DEVICE_ID)
        with self.assertRaisesRegex(FlowAbort, "already_configured"):
            await self.flow().async_step_user({"host": HOST})
        new_host = "192.0.2.46"
        self.assertEqual(
            await self.flow(entry).async_step_reconfigure({"host": new_host}),
            "reconfigure_successful",
        )
        self.receiver.identify.return_value = "00005e005302"
        with self.assertRaisesRegex(FlowAbort, "unique_id_mismatch"):
            await self.flow(entry).async_step_reconfigure({"host": HOST})
        result = await self.flow(entry).async_step_reconfigure({"host": ""})
        self.assertEqual(result["errors"], {"host": "invalid_host"})
        self.assertEqual(entry.data, {"host": new_host})

    async def test_invalid_address_wrong_model_and_offline(self):
        form = await self.flow().async_step_user({"host": "invalid.example"})
        self.assertEqual(form["errors"], {"host": "invalid_host"})
        self.hass.session.assert_not_called()
        for error, key in (
            (integration.WrongReceiver(), "wrong_receiver"),
            (TimeoutError(), "cannot_connect"),
        ):
            self.receiver.identify.side_effect = error
            form = await self.flow().async_step_user({"host": HOST})
            self.assertEqual(form["errors"], {"base": key})
        self.assertFalse(self.hass.configured)

    async def test_existing_eq_entry_keeps_identity_and_numbers(self):
        entry = SimpleNamespace(entry_id="existing", unique_id=DEVICE_ID, data={"host": HOST})
        self.assertEqual(config_flow.SonyFlow.VERSION, 1)
        await self.load(entry)
        self.assertEqual(entry.runtime_data.receiver_id, DEVICE_ID)
        self.hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
            entry, ["number"]
        )
        self.receiver.set_level.assert_not_awaited()
        await self.unload(entry)
        self.assertFalse(self.hass.modules)

    async def test_retry_after_setup_failure_and_failed_unload(self):
        entry = await self.flow().async_step_user({"host": HOST})
        self.receiver.read.side_effect = TimeoutError()
        with self.assertRaises(UpdateFailed):
            await integration.async_setup_entry(self.hass, entry)
        self.assertFalse(self.hass.modules)
        self.receiver.read.side_effect = None
        await self.load(entry)
        self.hass.config_entries.async_unload_platforms.return_value = False
        self.assertFalse(await integration.async_unload_entry(self.hass, entry))
        self.assertEqual(self.hass.modules, {integration.SCRIPT_URL})
        self.hass.config_entries.async_unload_platforms.return_value = True
        await self.unload(entry)
        self.assertFalse(self.hass.modules)
        await self.load(entry)
        self.hass.http.async_register_static_paths.assert_awaited_once()

    async def test_entries_share_module_and_survive_other_entry_failure(self):
        card = await self.flow().async_step_user({})
        eq = await self.flow().async_step_user({"host": HOST})
        await self.load(card)
        self.receiver.identify.return_value = "00005e005302"
        with self.assertRaises(UpdateFailed):
            await integration.async_setup_entry(self.hass, eq)
        self.assertEqual(self.hass.modules, {integration.SCRIPT_URL})
        self.receiver.identify.return_value = DEVICE_ID
        await self.load(eq)
        await self.unload(card)
        self.assertEqual(self.hass.modules, {integration.SCRIPT_URL})
        await self.load(card)
        await self.unload(eq)
        self.assertEqual(self.hass.modules, {integration.SCRIPT_URL})
        await self.load(eq)
        await asyncio.gather(self.unload(card), self.unload(eq))
        self.assertFalse(self.hass.modules)
        self.hass.http.async_register_static_paths.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
