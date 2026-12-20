"""Small, strictly scoped client for the STR-DN1080 audio settings API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from math import isfinite
import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from aiohttp import ClientSession

MODEL = "STR-DN1080"
PRIVATE_NETWORKS = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
EQ = {
    "frontBassLevel": "Front bass",
    "frontTrebleLevel": "Front treble",
    "surroundBassLevel": "Surround bass",
    "surroundTrebleLevel": "Surround treble",
}
TRIM = {
    "frontLLevel": "Front left trim",
    "frontRLevel": "Front right trim",
    "surroundLLevel": "Surround left trim",
    "surroundRLevel": "Surround right trim",
}


class SonyError(Exception):
    """A command failed or its result could not be verified."""


class WrongReceiver(SonyError):
    """The address does not belong to the expected receiver."""


def private_host(host: str) -> str:
    """Accept a private IPv4 literal only. No URLs, ports or DNS resolution."""
    address = IPv4Address(host.strip())
    if not any(address in network for network in PRIVATE_NETWORKS):
        raise ValueError("Expected a private IPv4 address")
    return str(address)


@dataclass(frozen=True)
class Level:
    value: float
    minimum: float
    maximum: float
    step: float

    def accepts(self, value: float) -> bool:
        """These steps are integral or half-integral, exactly representable."""
        return (
            type(value) in (int, float)
            and self.minimum <= value <= self.maximum
            and (value - self.minimum) % self.step == 0
        )


@dataclass(frozen=True)
class Snapshot:
    power: str
    pure_direct: str | None
    optimizer: str | None
    levels: dict[str, Level]


def _level(row: dict, step: float) -> Level | None:
    """Fail closed for a missing, disabled, ambiguous or malformed channel."""
    choices = row.get("candidate")
    if (
        row.get("isAvailable") is not True
        or not isinstance(choices, list)
        or len(choices) != 1
        or not isinstance(choices[0], dict)
        or choices[0].get("isAvailable") is not True
    ):
        return None
    candidate = choices[0]
    fields = (
        row.get("currentValue"), candidate.get("min"),
        candidate.get("max"), candidate.get("step"),
    )
    if any(type(x) not in (str, float, int) for x in fields):
        return None
    try:
        level = Level(*(float(x) for x in fields))
    except (ValueError, OverflowError):
        return None
    if (
        level.step != step
        or not -10 <= level.minimum < level.maximum <= 10
        or level.minimum % step
        or level.maximum % step
        or not level.accepts(level.value)
    ):
        return None
    return level


class SonyAudio:
    """Read the receiver and write one whitelisted, validated setting at a time."""

    def __init__(self, session: ClientSession, host: str) -> None:
        self.session = session
        self.host = private_host(host)
        self._url = f"http://{self.host}:10000/sony"
        self._lock = asyncio.Lock()

    async def _call(
        self, service: str, method: str, version: str, params: list
    ) -> Any:
        body = {"id": 1, "method": method, "version": version, "params": params}
        async with asyncio.timeout(5):
            async with self.session.post(
                f"{self._url}/{service}", json=body, allow_redirects=False
            ) as response:
                if response.status != 200:
                    raise SonyError(f"{method} returned HTTP {response.status}")
                try:
                    reply = await response.json(content_type=None)
                except ValueError as exc:
                    raise SonyError(f"{method} returned invalid JSON") from exc
        if not isinstance(reply, dict) or reply.get("id") != 1:
            raise SonyError(f"Unexpected response to {method}")
        if "error" in reply:
            raise SonyError(f"Receiver rejected {method}")
        result = reply.get("result")
        if not isinstance(result, list):
            raise SonyError(f"Missing result from {method}")
        if method.startswith("set"):
            return None  # A separate read below confirms the actual stored value.
        if len(result) != 1:
            raise SonyError(f"Unexpected result from {method}")
        return result[0]

    async def _system(self, method: str, version: str) -> dict:
        info = await self._call("system", method, version, [])
        if not isinstance(info, dict):
            raise SonyError(f"Invalid {method} response")
        return info

    async def identify(self) -> str:
        """Bind the entry to this device, even if its LAN address later changes."""
        interface = await self._system("getInterfaceInformation", "1.0")
        if interface.get("modelName") != MODEL:
            raise WrongReceiver("Expected a Sony STR-DN1080")
        info = await self._system("getSystemInformation", "1.3")
        mac = str(info.get("macAddr", "")).lower().replace(":", "").replace("-", "")
        if not re.fullmatch("[0-9a-f]{12}", mac) or mac in ("0" * 12, "f" * 12):
            raise WrongReceiver("Missing receiver identifier")
        return mac

    async def _settings(self, method: str, version: str) -> dict[str, dict]:
        rows = await self._call("audio", method, version, [{"target": ""}])
        if not isinstance(rows, list):
            raise SonyError(f"Invalid {method} result")
        items = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("target"), str):
                raise SonyError(f"Invalid setting in {method}")
            if row["target"] in items:
                raise SonyError(f"Duplicate setting in {method}")
            items[row["target"]] = row
        return items

    async def _read(self) -> Snapshot:
        power = (await self._system("getPowerStatus", "1.1")).get("status")
        if power in ("off", "standby"):
            return Snapshot(power, None, None, {})
        if power != "active":
            raise SonyError("Unknown power state")
        sound = await self._settings("getSoundSettings", "1.1")
        direct = sound.get("pureDirect", {}).get("currentValue")
        optimizer = sound.get("optimizer", {}).get("currentValue")
        levels = {}
        if direct == "off":
            eq = await self._settings("getCustomEqualizerSettings", "1.0")
            for key in EQ:
                if level := _level(eq.get(key, {}), 1.0):
                    levels[key] = level
        speakers = await self._settings("getSpeakerSettings", "1.0")
        for key in TRIM:
            if level := _level(speakers.get(key, {}), 0.5):
                levels[key] = level
        return Snapshot(power, direct, optimizer, levels)

    async def read(self) -> Snapshot:
        async with self._lock:
            return await self._read()

    async def set_level(self, receiver_id: str, target: str, value: float) -> Snapshot:
        """Serialize edits with polls and never retry a write with uncertain outcome."""
        if target not in EQ and target not in TRIM:
            raise SonyError("Unsupported Sony channel")
        if type(value) not in (int, float) or not isfinite(value):
            raise SonyError("Invalid level")
        async with self._lock:
            if await self.identify() != receiver_id:
                raise WrongReceiver("Receiver identity changed. Check the IP address.")
            current = await self._read()
            if current.power != "active":
                raise SonyError("The receiver is in standby")
            if target in EQ and current.pure_direct != "off":
                raise SonyError("Check Pure Direct before adjusting the equalizer")
            level = current.levels.get(target)
            if level is None:
                raise SonyError("This channel is currently unavailable")
            if not level.accepts(value):
                raise SonyError("Level is outside the channel range or step")
            if level.value == value:
                return current
            method = "setCustomEqualizerSettings" if target in EQ else "setSpeakerSettings"
            setting = {"target": target, "value": f"{value:g}"}
            await self._call("audio", method, "1.0", [{"settings": [setting]}])
            for delay in (0, 0.3):
                if delay:
                    await asyncio.sleep(delay)
                after = await self._read()
                updated = after.levels.get(target)
                if updated and updated.value == value:
                    return after
            raise SonyError("The receiver did not confirm the requested level")
