"""Local, read-only receiver identification during setup and reconfiguration."""

from typing import Any

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import COMMUNICATION_ERRORS, DASHBOARD_ID, DOMAIN, NAME
from .audio import SonyAudio, WrongReceiver, private_host

USER_SCHEMA = probatio.Schema({probatio.Optional(CONF_HOST): str})
RECONFIGURE_SCHEMA = probatio.Schema({probatio.Required(CONF_HOST): str})


class SonyFlow(ConfigFlow, domain=DOMAIN):
    """Only allow an address change if the receiver identity matches."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A blank address installs just the dashboard module."""
        if user_input is not None and not user_input.get(CONF_HOST, "").strip():
            await self.async_set_unique_id(DASHBOARD_ID)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"{NAME} (card only)", data={})
        return await self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Never turn a card-only entry into a different device identity."""
        if self._get_reconfigure_entry().unique_id == DASHBOARD_ID:
            return self.async_abort(reason="dashboard_only")
        return await self._form("reconfigure", user_input)

    async def _form(self, step: str, user_input: dict | None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        errors = {}
        if user_input is not None:
            try:
                host = private_host(user_input.get(CONF_HOST, ""))
                client = SonyAudio(async_get_clientsession(self.hass), host)
                identifier = await client.identify()
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            except WrongReceiver:
                errors["base"] = "wrong_receiver"
            except COMMUNICATION_ERRORS:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(identifier)
                data = {CONF_HOST: host}
                if entry is not None:
                    self._abort_if_unique_id_mismatch()
                    self._async_abort_entries_match(data)
                    return self.async_update_reload_and_abort(entry, data_updates=data)
                self._abort_if_unique_id_configured()
                self._async_abort_entries_match(data)
                return self.async_create_entry(title=f"{NAME} (EQ)", data=data)
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA if entry else USER_SCHEMA,
                user_input or (entry.data if entry else {}),
            ),
            errors=errors,
        )
