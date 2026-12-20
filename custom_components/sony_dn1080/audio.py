"""Small, strictly scoped client for the STR-DN1080 audio settings API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
import json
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
    if not isinstance(host, str) or not host.isprintable():
        raise ValueError("Expected a private IPv4 address")
    address = IPv4Address(host.strip(" "))
    if not any(
        address in network
        and (
            network.prefixlen >= 31
            or address not in (network.network_address, network.broadcast_address)
        )
        for network in PRIVATE_NETWORKS
    ):
        raise ValueError("Expected a private IPv4 address")
    return str(address)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Never let a second id, target, availability flag or value win silently."""
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value
    return obj


def _invalid_constant(value: str) -> None:
    raise ValueError("Non-finite JSON number")


def _decode(body: str) -> Any:
    # Keep fractional values exact until the half-decibel grid is validated.
    # Sony returns decimal strings as well as JSON numbers.
    return json.loads(
        body,
        object_pairs_hook=_unique_object,
        parse_float=str,
        parse_constant=_invalid_constant,
    )


def _valid_value(value: object, step: float) -> bool:
    """Check the value itself. Subtracting the minimum can round away an error."""
    return (
        type(value) in (int, float)
        and -10 <= value <= 10
        and value % step == 0
    )


def _number(value: Any) -> float:
    """Parse Sony's documented integral or half-integral level fields."""
    if isinstance(value, str):
        if not re.fullmatch(r"[+-]?[0-9]{1,2}(?:\.[05]0*)?", value):
            raise ValueError("Invalid Sony decimal")
        value = float(value)
    if not _valid_value(value, 0.5):
        raise ValueError("Invalid Sony level")
    return float(value)


@dataclass(frozen=True)
class Level:
    value: float
    minimum: float
    maximum: float
    step: float

    def accepts(self, value: float) -> bool:
        """These steps are integral or half-integral, exactly representable."""
        return _valid_value(value, self.step) and self.minimum <= value <= self.maximum


@dataclass(frozen=True)
class Snapshot:
    power: str
    pure_direct: str | None
    optimizer: str | None
    levels: dict[str, Level]


def _level(row: dict, step: float) -> Level | None:
    """Fail closed for a missing, disabled, ambiguous or malformed channel."""
    choices = row.get("candidate")
    expected_type = "integerTarget" if step == 1 else "doubleNumberTarget"
    if (
        row.get("isAvailable") is not True
        or row.get("type", expected_type) != expected_type
        or not isinstance(choices, list)
        or len(choices) != 1
        or not isinstance(choices[0], dict)
        or choices[0].get("isAvailable") is not True
    ):
        return None
    candidate = choices[0]
    if "target" in candidate and candidate["target"] != row.get("target"):
        return None
    fields = (
        row.get("currentValue"),
        candidate.get("min"),
        candidate.get("max"),
        candidate.get("step"),
    )
    try:
        level = Level(*(_number(x) for x in fields))
        if "value" in candidate and _number(candidate["value"]) != level.value:
            return None
    except ValueError:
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


def _sound_option(row: dict, allowed: tuple[str, ...]) -> str | None:
    """A missing or ambiguous Pure Direct value cannot enable EQ writes."""
    value = row.get("currentValue")
    if row.get("isAvailable") is not True or value not in allowed:
        return None
    if "candidate" in row:
        choices = row["candidate"]
        if not isinstance(choices, list) or not all(isinstance(c, dict) for c in choices):
            return None
        matches = [c for c in choices if c.get("value") == value]
        if len(matches) != 1 or matches[0].get("isAvailable") is not True:
            return None
    return value


class SonyAudio:
    """Read the receiver and write one whitelisted, validated setting at a time."""

    def __init__(self, session: ClientSession, host: str) -> None:
        self.session = session
        self.host = private_host(host)
        self._url = f"http://{self.host}:10000/sony"
        self._lock = asyncio.Lock()
        self._request_id = 0

    async def _call(
        self, service: str, method: str, version: str, params: list
    ) -> Any:
        self._request_id += 1
        body = {
            "id": self._request_id,
            "method": method,
            "version": version,
            "params": params,
        }
        async with asyncio.timeout(5):
            async with self.session.post(
                f"{self._url}/{service}", json=body, allow_redirects=False
            ) as response:
                if response.status != 200:
                    raise SonyError(f"{method} returned HTTP {response.status}")
                try:
                    reply = await response.json(content_type=None, loads=_decode)
                except (ValueError, RecursionError) as exc:
                    raise SonyError(f"{method} returned invalid JSON") from exc
        if (
            not isinstance(reply, dict)
            or type(reply.get("id")) is not int
            or reply["id"] != body["id"]
        ):
            raise SonyError(f"Unexpected response to {method}")
        if "error" in reply:
            raise SonyError(f"Receiver rejected {method}")
        result = reply.get("result")
        if not isinstance(result, list):
            raise SonyError(f"Missing result from {method}")
        if method.startswith("set"):
            if result:
                raise SonyError(f"Unexpected acknowledgement for {method}")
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
        async with self._lock:
            return await self._identify()

    async def _identify(self) -> str:
        interface = await self._system("getInterfaceInformation", "1.0")
        if interface.get("modelName") != MODEL:
            raise WrongReceiver("Expected a Sony STR-DN1080")
        info = await self._system("getSystemInformation", "1.3")
        raw = info.get("macAddr")
        if not isinstance(raw, str) or not re.fullmatch(
            r"[0-9a-f]{2}([:-]?)(?:[0-9a-f]{2}\1){4}[0-9a-f]{2}", raw, re.I
        ):
            raise WrongReceiver("Missing receiver identifier")
        mac = raw.lower().replace(":", "").replace("-", "")
        if mac == "0" * 12 or int(mac[:2], 16) & 1:
            raise WrongReceiver("Invalid receiver identifier")
        return mac

    async def _settings(self, method: str, version: str) -> dict[str, dict]:
        rows = await self._call("audio", method, version, [{"target": ""}])
        if not isinstance(rows, list):
            raise SonyError(f"Invalid {method} result")
        items = {}
        seen = set()
        for row in rows:
            key = row.get("target") if isinstance(row, dict) else None
            if (
                not isinstance(key, str)
                or not key
                or not key.isprintable()
                or not key.isascii()
                or not key[0].isalpha()
                or key.strip() != key
            ):
                raise SonyError(f"Invalid setting in {method}")
            if key.casefold() in seen:
                raise SonyError(f"Duplicate setting in {method}")
            seen.add(key.casefold())
            items[key] = row
        return items

    async def _read(self) -> Snapshot:
        power = (await self._system("getPowerStatus", "1.1")).get("status")
        if power in ("off", "standby"):
            return Snapshot(power, None, None, {})
        if power != "active":
            raise SonyError("Unknown power state")
        sound = await self._settings("getSoundSettings", "1.1")
        direct = _sound_option(sound.get("pureDirect", {}), ("off", "on"))
        optimizer = _sound_option(sound.get("optimizer", {}), ("off", "low", "normal"))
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

    async def read(self, receiver_id: str | None = None) -> Snapshot:
        """Never report a different receiver's settings after a DHCP change."""
        async with self._lock:
            snapshot = await self._read()
            if snapshot.power == "active" and receiver_id is not None:
                if await self._identify() != receiver_id:
                    raise WrongReceiver("Check the receiver IP address")
            return snapshot

    async def set_level(self, receiver_id: str, target: str, value: float) -> Snapshot:
        """Serialize edits with polls and never retry a write with uncertain outcome."""
        if not isinstance(target, str) or (target not in EQ and target not in TRIM):
            raise SonyError("Unsupported Sony channel")
        if not _valid_value(value, 1.0 if target in EQ else 0.5):
            raise SonyError("Invalid level")
        if not isinstance(receiver_id, str) or not re.fullmatch(r"[0-9a-f]{12}", receiver_id):
            raise WrongReceiver("Invalid receiver identifier")
        async with self._lock:
            current = await self._read()
            if await self._identify() != receiver_id:
                raise WrongReceiver("Receiver identity changed. Check the IP address.")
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
            # The configuration reads above can span multiple network requests.
            # A source or power change can make the original data stale.
            if target in EQ:
                options = await self._settings("getSoundSettings", "1.1")
                if _sound_option(options.get("pureDirect", {}), ("off", "on")) != "off":
                    raise SonyError("Check Pure Direct before adjusting the equalizer")
            if (await self._system("getPowerStatus", "1.1")).get("status") != "active":
                raise SonyError("Power changed during adjustment")
            method = "setCustomEqualizerSettings" if target in EQ else "setSpeakerSettings"
            setting = {"target": target, "value": f"{value:g}" if value else "0"}
            await self._call("audio", method, "1.0", [{"settings": [setting]}])
            # Allow one delayed read only for an unchanged value. Do not resend.
            for delay in (0, 0.3):
                if delay:
                    await asyncio.sleep(delay)
                if await self._identify() != receiver_id:
                    raise WrongReceiver("Receiver identity changed during verification")
                after = await self._read()
                updated = after.levels.get(target)
                if updated is None or (
                    updated.minimum, updated.maximum, updated.step
                ) != (level.minimum, level.maximum, level.step):
                    break
                if updated.value == value:
                    return after
                if updated.value != level.value:
                    break
            raise SonyError("The receiver did not confirm the requested level")
