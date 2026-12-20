"""Sony STR-DN1080 dashboard remote with optional local audio controls."""

from datetime import timedelta
import logging
from pathlib import Path

from aiohttp import ClientError

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .audio import Snapshot, SonyAudio, SonyError, WrongReceiver

DOMAIN = "sony_dn1080"
NAME = "Sony STR-DN1080 Remote"
DASHBOARD_ID = "dashboard_only"
VERSION = "2.0.1"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
SCRIPT_URL = f"{STATIC_URL}/sony-dn1080-remote.js?v={VERSION}"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.NUMBER]
COMMUNICATION_ERRORS = (SonyError, ClientError, OSError, TimeoutError)


class SonyCoordinator(DataUpdateCoordinator[Snapshot]):
    """Share one receiver snapshot across all eight numbers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=NAME,
            update_interval=timedelta(seconds=15),
            always_update=False,
        )
        self.client = SonyAudio(async_get_clientsession(hass), entry.data[CONF_HOST])
        self.receiver_id = entry.unique_id

    async def _async_setup(self) -> None:
        try:
            if await self.client.identify() != self.receiver_id:
                raise WrongReceiver("Check the receiver IP address")
        except COMMUNICATION_ERRORS as exc:
            raise UpdateFailed(str(exc)) from exc

    async def _async_update_data(self) -> Snapshot:
        try:
            return await self.client.read(self.receiver_id)
        except COMMUNICATION_ERRORS as exc:
            raise UpdateFailed(str(exc)) from exc

    async def set_level(self, target: str, value: float) -> None:
        try:
            result = await self.client.set_level(self.receiver_id, target, value)
        except COMMUNICATION_ERRORS as exc:
            # The hardware may have accepted the write before a response was lost.
            # Refresh the actual values, without resending the command.
            await self.async_request_refresh()
            raise HomeAssistantError(str(exc) or "Sony receiver unavailable") from exc
        self.async_set_updated_data(result)


type SonyEntry = ConfigEntry[SonyCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the card directory once per Home Assistant run."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(STATIC_DIR), False)]
    )
    # Only successful entries own the module. Two entries can unload concurrently,
    # so checking for other entries in LOADED state could remove the URL twice.
    hass.data[DOMAIN] = set()
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SonyEntry) -> bool:
    """Load the remote, connecting to Sony only for an EQ-enabled entry."""
    if entry.unique_id != DASHBOARD_ID:
        coordinator = SonyCoordinator(hass, entry)
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    active: set[str] = hass.data[DOMAIN]
    if not active:
        add_extra_js_url(hass, SCRIPT_URL)
    active.add(entry.entry_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SonyEntry) -> bool:
    """Keep the card available until the final successful unload."""
    if entry.unique_id != DASHBOARD_ID:
        if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
            return False
    active: set[str] = hass.data[DOMAIN]
    if entry.entry_id in active:
        active.remove(entry.entry_id)
        if not active:
            remove_extra_js_url(hass, SCRIPT_URL)
    return True
