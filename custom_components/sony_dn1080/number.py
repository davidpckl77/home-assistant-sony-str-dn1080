"""Expose only adjustable front and surround channels."""

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, NAME, SonyCoordinator, SonyEntry
from .audio import EQ, MODEL, TRIM, Level

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: SonyEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the eight numbers, including those disabled by the current sound mode."""
    async_add_entities(
        SonyLevel(entry.runtime_data, key, title)
        for key, title in (EQ | TRIM).items()
    )


class SonyLevel(CoordinatorEntity[SonyCoordinator], NumberEntity):
    """A real level reported by Sony. No restore or optimistic state."""

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = "dB"

    def __init__(self, coordinator: SonyCoordinator, target: str, title: str) -> None:
        super().__init__(coordinator)
        self.target = target
        self._attr_name = title
        self._attr_unique_id = f"{coordinator.receiver_id}_{target}"
        self._attr_icon = "mdi:equalizer" if target in EQ else "mdi:speaker"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.receiver_id)},
            name=NAME,
            manufacturer="Sony",
            model=MODEL,
        )

    @property
    def level(self) -> Level | None:
        return self.coordinator.data.levels.get(self.target)

    @property
    def available(self) -> bool:
        return super().available and self.level is not None

    @property
    def native_value(self) -> float | None:
        return self.level.value if self.level else None

    @property
    def native_min_value(self) -> float:
        return self.level.minimum if self.level else -10

    @property
    def native_max_value(self) -> float:
        return self.level.maximum if self.level else 10

    @property
    def native_step(self) -> float:
        return self.level.step if self.level else (1.0 if self.target in EQ else 0.5)

    @property
    def capability_attributes(self) -> dict[str, Any]:
        """These identifiers remain visible even during standby."""
        return {
            **super().capability_attributes,
            "sony_target": self.target,
            "sony_host": self.coordinator.client.host,
        }

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "sony_power": data.power,
            "sony_pure_direct": data.pure_direct,
            "sony_optimizer": data.optimizer,
        }

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.set_level(self.target, value)
