"""Offline protocol and guard tests. No Home Assistant install or network needed."""

import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "sony_dn1080"
SPEC = importlib.util.spec_from_file_location("sony_test_audio", COMPONENT / "audio.py")
audio = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audio
SPEC.loader.exec_module(audio)

# Documentation-only TEST-NET-1 address and RFC 7042 example MAC.
HOST = "192.0.2.45"
IDENTIFIER = "00005e005301"
FRONT_BASS = "frontBassLevel"
LEFT_TRIM = "frontLLevel"


def channel(key, value, step, available=True):
    return {
        "target": key,
        "isAvailable": available,
        "currentValue": str(value),
        "candidate": [{"isAvailable": True, "min": -10, "max": 10, "step": step}],
    }


class Response:
    def __init__(self, data, status=200):
        self.data = data
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self, **kwargs):
        await asyncio.sleep(0)
        return self.data


class Receiver:
    """Emulate Sony responses with synthetic settings and record all calls."""

    def __init__(self):
        self.calls = []
        self.writes = []
        self.reject = False
        self.ignore = False
        self.replies = {
            "getInterfaceInformation": {"modelName": "STR-DN1080"},
            "getSystemInformation": {"macAddr": "00:00:5e:00:53:01"},
            "getPowerStatus": {"status": "active"},
            "getSoundSettings": [
                {"target": "pureDirect", "currentValue": "off"},
                {"target": "optimizer", "currentValue": "low"},
            ],
            "getCustomEqualizerSettings": [
                channel("frontBassLevel", 1, 1),
                channel("frontTrebleLevel", 0, 1),
                channel("surroundBassLevel", -2, 1),
                channel("surroundTrebleLevel", 2, 1),
                channel("centerBassLevel", 0, 1, False),
            ],
            "getSpeakerSettings": [
                channel("frontLLevel", -0.5, 0.5),
                channel("frontRLevel", 0.5, 0.5),
                channel("surroundLLevel", 1, 0.5),
                channel("surroundRLevel", -1, 0.5),
                channel("subwooferLevel", 0, 0.5, False),
            ],
        }

    def post(self, url, *, json, allow_redirects):
        assert not allow_redirects
        method = json["method"]
        self.calls.append(method)
        route = "audio" if method.endswith("Settings") else "system"
        assert url == f"http://{HOST}:10000/sony/{route}"
        assert json["version"] == {
            "getSystemInformation": "1.3",
            "getPowerStatus": "1.1",
            "getSoundSettings": "1.1",
        }.get(method, "1.0")
        if method in self.replies:
            assert json["params"] == ([{"target": ""}] if route == "audio" else [])
            return Response({"id": 1, "result": [self.replies[method]]})
        assert method in ("setSpeakerSettings", "setCustomEqualizerSettings")
        self.writes.append(json)
        if self.reject:
            return Response({"id": 1, "error": [3, "Rejected"]})
        if not self.ignore:
            (entry,) = json["params"]
            (setting,) = entry["settings"]
            for row in self.replies["get" + method[3:]]:
                if row["target"] == setting["target"]:
                    row["currentValue"] = setting["value"]
        return Response({"id": 1, "result": []})


class AudioTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.device = Receiver()
        # Permit TEST-NET-1 only while constructing the mock. Production and
        # the validation tests below continue to require private LAN addresses.
        with patch.object(audio, "PRIVATE_NETWORKS", (audio.IPv4Network(f"{HOST}/32"),)):
            self.client = audio.SonyAudio(self.device, HOST)

    def test_package_syntax_and_metadata(self):
        for path in COMPONENT.glob("*.py"):
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
        language = json.loads((COMPONENT / "translations/en.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], language["title"])
        self.assertEqual(manifest["domain"], COMPONENT.name)
        self.assertTrue(manifest["config_flow"])
        self.assertEqual(manifest["requirements"], [])

    def test_restrict_addresses(self):
        for host in (HOST, "127.0.0.1", "169.254.1.1", "::1", "receiver.example",
                     f"{HOST}:10000", f"http://{HOST}", f"{HOST}/example"):
            with self.assertRaises(ValueError):
                audio.private_host(host)
        for network in audio.PRIVATE_NETWORKS:
            host = str(network[1])
            self.assertEqual(audio.private_host(host), host)

    async def test_read_only_setup(self):
        self.assertEqual(await self.client.identify(), IDENTIFIER)
        snapshot = await self.client.read()
        self.assertEqual(len(snapshot.levels), 8)
        self.assertEqual(snapshot.levels[LEFT_TRIM].value, -0.5)
        self.assertEqual(snapshot.levels["surroundBassLevel"].value, -2)
        self.assertEqual(snapshot.levels["surroundTrebleLevel"].step, 1)
        self.assertEqual(snapshot.levels["frontRLevel"].step, 0.5)
        self.assertEqual(snapshot.optimizer, "low")
        self.assertEqual(snapshot.pure_direct, "off")
        self.assertEqual(self.device.writes, [])

    async def test_standby_blocks_all_edits(self):
        self.device.replies["getPowerStatus"]["status"] = "standby"
        self.assertEqual((await self.client.read()).levels, {})
        self.assertEqual(self.device.calls, ["getPowerStatus"])
        for target in (LEFT_TRIM, FRONT_BASS):
            with self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, target, 1)
        self.assertEqual(self.device.writes, [])

    async def test_bypass_or_missing_mode_blocks_eq(self):
        for mode in ("on", "", None):
            self.device.replies["getSoundSettings"][0]["currentValue"] = mode
            self.assertEqual(set((await self.client.read()).levels), set(audio.TRIM))
            with self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, FRONT_BASS, 1)
        self.assertEqual(self.device.writes, [])

    async def test_require_same_model_and_mac(self):
        with self.assertRaises(audio.WrongReceiver):
            await self.client.set_level("00005e005302", LEFT_TRIM, 1)
        self.device.replies["getInterfaceInformation"]["modelName"] = "STR-DN1070"
        with self.assertRaises(audio.WrongReceiver):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 1)
        self.assertEqual(self.device.writes, [])

    async def test_invalid_writes_blocked(self):
        for target, value in (
            ("subwooferLevel", 0), ("centerBassLevel", 1), ("other", 4),
            (LEFT_TRIM, 0.25), (FRONT_BASS, -10.5), (FRONT_BASS, 0.5),
            (FRONT_BASS, True), (FRONT_BASS, float("nan")),
            (LEFT_TRIM, float("inf")), (LEFT_TRIM, -11),
        ):
            with self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, target, value)
        self.assertEqual(self.device.writes, [])

    async def test_availability_and_range_checked_again_before_write(self):
        await self.client.read()
        row = self.device.replies["getSpeakerSettings"][0]
        row["candidate"][0]["min"] = -5
        with self.assertRaises(audio.SonyError):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, -6)
        for disabled in (row, row["candidate"][0]):
            disabled["isAvailable"] = False
            with self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, 0)
            disabled["isAvailable"] = True
        row["currentValue"] = "nan"
        with self.assertRaises(audio.SonyError):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 1)
        self.assertEqual(self.device.writes, [])

    async def test_exact_payload_and_readback(self):
        for target, value, method in (
            (FRONT_BASS, -3.0, "setCustomEqualizerSettings"),
            (LEFT_TRIM, 1.5, "setSpeakerSettings"),
        ):
            snapshot = await self.client.set_level(IDENTIFIER, target, value)
            self.assertEqual(self.device.writes[-1], {
                "id": 1, "version": "1.0", "method": method,
                "params": [{"settings": [{"target": target, "value": f"{value:g}"}]}],
            })
            self.assertEqual(snapshot.levels[target].value, value)
            self.assertEqual(self.device.calls[-1], "getSpeakerSettings")
        self.assertEqual(len(self.device.writes), 2)

    async def test_repeated_edits_are_serialized(self):
        await asyncio.gather(*(
            self.client.set_level(IDENTIFIER, LEFT_TRIM, -1.5) for _ in range(3)
        ))
        self.assertEqual(len(self.device.writes), 1)

    async def test_rejected_or_unconfirmed_write_never_retried(self):
        self.device.reject = True
        with self.assertRaisesRegex(audio.SonyError, "rejected"):
            await self.client.set_level(IDENTIFIER, FRONT_BASS, 4)
        self.device.reject = False
        self.device.ignore = True
        with self.assertRaisesRegex(audio.SonyError, "did not confirm"):
            await self.client.set_level(IDENTIFIER, FRONT_BASS, 4)
        self.assertEqual(len(self.device.writes), 2)

    async def test_malformed_replies_and_redirects(self):
        for response in (
            Response({"id": 1, "result": []}), Response(None, 302),
            Response({"id": 2, "result": [{"status": "active"}]}),
            Response({"id": 1, "result": [None]}), Response(None),
        ):
            self.device.post = lambda *args, **kwargs: response
            with self.assertRaises(audio.SonyError):
                await self.client.read()


if __name__ == "__main__":
    unittest.main()
