"""Sony STR-DN1080 equalizer and channel trim controls alongside Songpal."""

from datetime import timedelta
import logging

from aiohttp import ClientError

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .audio import Snapshot, SonyAudio, SonyError, WrongReceiver

DOMAIN = "sony_dn1080"
NAME = "Sony STR-DN1080 EQ"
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
            return await self.client.read()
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


async def async_setup_entry(hass: HomeAssistant, entry: SonyEntry) -> bool:
    """Connect to the receiver without changing any settings."""
    coordinator = SonyCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SonyEntry) -> bool:
    """Remove the number entities and their listeners."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
