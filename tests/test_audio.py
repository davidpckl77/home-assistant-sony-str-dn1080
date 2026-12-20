"""Offline protocol and guard tests. No Home Assistant install or network needed."""

import asyncio
from copy import deepcopy
import importlib.util
import json
from math import inf, nextafter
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
    def __init__(self, data, status=200, *, raw=None):
        self.data = data
        self.status = status
        self.raw = raw

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self, *, content_type, loads):
        assert content_type is None
        await asyncio.sleep(0)
        return loads(self.raw if self.raw is not None else json.dumps(self.data))


class Receiver:
    """Emulate Sony responses with synthetic settings and record all calls."""

    def __init__(self):
        self.calls = []
        self.request_ids = []
        self.writes = []
        self.reject = False
        self.ignore = False
        self.intercept = None
        self.replies = {
            "getInterfaceInformation": {"modelName": "STR-DN1080"},
            "getSystemInformation": {"macAddr": "00:00:5e:00:53:01"},
            "getPowerStatus": {"status": "active"},
            "getSoundSettings": [
                {"target": "pureDirect", "currentValue": "off", "isAvailable": True},
                {"target": "optimizer", "currentValue": "low", "isAvailable": True},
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
        self.request_ids.append(json["id"])
        route = "audio" if method.endswith("Settings") else "system"
        assert url == f"http://{HOST}:10000/sony/{route}"
        assert json["version"] == {
            "getSystemInformation": "1.3",
            "getPowerStatus": "1.1",
            "getSoundSettings": "1.1",
        }.get(method, "1.0")
        response = self._reply(json, route)
        if self.intercept:
            return self.intercept(method, response)
        return response

    def _reply(self, request, route):
        method, request_id = request["method"], request["id"]
        if method in self.replies:
            assert request["params"] == ([{"target": ""}] if route == "audio" else [])
            return Response({"id": request_id, "result": [deepcopy(self.replies[method])]})
        assert method in ("setSpeakerSettings", "setCustomEqualizerSettings")
        self.writes.append(request)
        if self.reject:
            return Response({"id": request_id, "error": [3, "Rejected"]})
        if not self.ignore:
            (entry,) = request["params"]
            (setting,) = entry["settings"]
            for row in self.replies["get" + method[3:]]:
                if row["target"] == setting["target"]:
                    row["currentValue"] = setting["value"]
                    if "value" in row["candidate"][0]:
                        row["candidate"][0]["value"] = setting["value"]
        return Response({"id": request_id, "result": []})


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

    def test_reject_nonliteral_hosts_and_block_boundaries(self):
        for network in audio.PRIVATE_NETWORKS:
            host = str(network[-2])
            self.assertEqual(audio.private_host(f" {host} "), host)
            for invalid in (
                None, True, int(network[1]), network[1].packed,
                str(network.network_address), str(network.broadcast_address),
                f"{host}:80", f"admin@{host}", f"//{host}", f"{host}\n",
                f"{host}/", f"{host}?q=x", f"{host}#frag", f"::ffff:{host}",
                ".".join(["0" + host.split(".")[0], *host.split(".")[1:]]),
            ):
                with self.subTest(host=invalid), self.assertRaises(ValueError):
                    audio.SonyAudio(self.device, invalid)
        self.assertEqual(self.device.calls, [])

    async def test_normalize_only_valid_receiver_identifiers(self):
        info = self.device.replies["getSystemInformation"]
        for valid in ("00-00-5E-00-53-01", "00005E005301", "00:00:5e:00:53:01"):
            info["macAddr"] = valid
            self.assertEqual(await self.client.identify(), IDENTIFIER)
        for bad in (
            None, 123456789012, "000000000000", "FF:FF:FF:FF:FF:FF", "01:00:5e:00:53:01",
            "00--00-5e-00-53-01", "00:00-5e:00:53:01", "00:005e005301", IDENTIFIER + ":",
            IDENTIFIER + "\n", "00:00:5g:00:53:01",
        ):
            info["macAddr"] = bad
            with self.subTest(mac=bad), self.assertRaises(audio.WrongReceiver):
                await self.client.identify()
        self.assertFalse(self.device.writes)

    async def test_bad_arguments_rejected_before_contact(self):
        for target in (None, [], {}, FRONT_BASS.upper(), FRONT_BASS + "\n"):
            with self.subTest(target=target), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, target, 0)
        for identity in ([], None, 123456789012, IDENTIFIER + "\n", IDENTIFIER[:-1]):
            with self.subTest(identity=identity), self.assertRaises(audio.WrongReceiver):
                await self.client.set_level(identity, LEFT_TRIM, 1)
        for value in (
            [], {}, None, True, "-1", 10**1000, inf, -inf, float("nan"),
            nextafter(1, 2), nextafter(1, 0), nextafter(-0.5, 0),
            nextafter(0, -1), nextafter(0, 1), nextafter(10, 11),
        ):
            with self.subTest(value=value), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, value)
        self.assertFalse(self.device.calls)

    def test_every_representable_setting_and_nearest_off_grid_floats(self):
        for step in (0.5, 1.0):
            level = audio.Level(0, -10, 10, step)
            for i in range(-20, 21):
                value = i / 2
                self.assertEqual(level.accepts(value), step == 0.5 or i % 2 == 0)
                for direction in (-inf, inf):
                    self.assertFalse(level.accepts(nextafter(value, direction)))

    def test_malformed_decimals_never_round_to_a_valid_reading(self):
        for value in (
            True, None, [], {}, "0.50000000000000001", "9.999999999999999999",
            "1_0", "1e-400", " 0", "0\n", "5 dB", "０", "00.01", "Infinity",
            float("nan"), -inf, 10**1000, 10.5, -10.5, 0.25,
        ):
            row = channel(LEFT_TRIM, 0, 0.5)
            row["currentValue"] = value
            with self.subTest(value=value):
                self.assertIsNone(audio._level(row, 0.5))

    def test_broken_ranges_and_candidate_disagreements_disable_channel(self):
        row = channel(LEFT_TRIM, "+0.50", 0.5)
        candidate = row["candidate"][0]
        candidate.update({"min": "-5.0", "max": "7.50", "value": 0.5, "step": "0.50"})
        self.assertEqual(audio._level(row, 0.5), audio.Level(0.5, -5, 7.5, 0.5))
        for change in (
            {"isAvailable": 1}, {"min": 0.25}, {"max": 10.5}, {"max": -5},
            {"max": -6}, {"min": 1}, {"max": False}, {"min": None}, {"step": 0},
            {"step": 1}, {"step": -0.5}, {"step": "0.50000000000000001"},
            {"value": 1}, {"target": "frontRLevel"},
        ):
            with self.subTest(candidate=change):
                bad = {**row, "candidate": [{**candidate, **change}]}
                self.assertIsNone(audio._level(bad, 0.5))
        for choices in (None, {}, [], [None], [candidate, candidate], [{"isAvailable": True}]):
            self.assertIsNone(audio._level({**row, "candidate": choices}, 0.5))
        self.assertIsNone(audio._level({**row, "type": "booleanTarget"}, 0.5))

    async def test_bad_channel_isolated_from_other_valid_readings(self):
        self.device.replies["getSpeakerSettings"][0]["candidate"] *= 2
        snapshot = await self.client.read()
        self.assertNotIn(LEFT_TRIM, snapshot.levels)
        self.assertEqual(len(snapshot.levels), 7)
        with self.assertRaises(audio.SonyError):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 1)
        self.assertFalse(self.device.writes)

    async def test_invalid_rows_and_ambiguous_keys_block_writes(self):
        rows = self.device.replies["getSoundSettings"]
        for row in (
            None, [], {}, {"target": 1}, {"target": " "}, {"target": "pureDirect "},
            {"target": "pureDirect\0"}, {"target": "pureDirect"}, {"target": "PUREDIRECT"},
        ):
            self.device.replies["getSoundSettings"] = [*rows, row]
            with self.subTest(row=row), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, FRONT_BASS, 0)
        self.assertFalse(self.device.writes)

    async def test_ambiguous_pure_direct_setting_disables_eq(self):
        rows = self.device.replies["getSoundSettings"]
        direct = rows[0]
        option = {"isAvailable": True, "value": "off"}
        for change in (
            {"currentValue": []}, {"isAvailable": False}, {"candidate": []},
            {"candidate": [None]}, {"candidate": [option, option]},
            {"candidate": [{**option, "isAvailable": False}]},
        ):
            rows[0] = {**direct, **change}
            with self.subTest(change=change), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, FRONT_BASS, 0)
        rows[0] = {"target": "pureDirect", "currentValue": "off"}
        with self.assertRaises(audio.SonyError):
            await self.client.set_level(IDENTIFIER, FRONT_BASS, 0)
        self.assertNotIn("getCustomEqualizerSettings", self.device.calls)
        self.assertFalse(self.device.writes)
        rows[0] = {**direct, "candidate": [option, {**option, "value": "on"}]}
        rows[1]["currentValue"] = {"unexpected": 3}
        snapshot = await self.client.read()
        self.assertEqual(snapshot.pure_direct, "off")
        self.assertIsNone(snapshot.optimizer)

    async def test_request_ids_are_unique_and_stale_responses_are_rejected(self):
        await self.client.read()
        self.assertEqual(len(set(self.device.request_ids)), len(self.device.calls))
        def stale(method, response):
            response.data["id"] = self.device.request_ids[0]
            return response

        self.device.intercept = stale
        with self.assertRaisesRegex(audio.SonyError, "Unexpected response"):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 0)
        self.assertFalse(self.device.writes)

    async def test_wire_parser_rejects_invalid_json_and_repeated_keys(self):
        for raw in (
            "{", '{"id":1,"id":1,"result":[]}',
            '{"id":1,"result":[{"status":"active","status":"off"}]}',
            '{"id":1,"result":[{"target":"a","target":"b"}]}',
            '{"id":1,"result":[{"status":"active","value":NaN}]}',
            '{"id":1,"result":[{"status":"active","value":Infinity}]}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audio._decode(raw)
            with self.subTest(raw=raw), self.assertRaises(audio.SonyError):
                self.device.intercept = lambda method, response: Response(None, raw=raw)
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, 0)
        self.assertFalse(self.device.writes)

    async def test_decimal_json_precision_preserved_on_input(self):
        def fractional(method, response):
            if method == "getSpeakerSettings":
                response.raw = json.dumps(response.data).replace('"-0.5"', '-0.50000000000000001')
            return response

        self.device.intercept = fractional
        with self.assertRaises(audio.SonyError):
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 0)
        self.assertFalse(self.device.writes)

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
                "id": self.device.calls.index(method) + 1, "version": "1.0", "method": method,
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

    async def test_boundary_values_and_noop(self):
        for target, values in ((FRONT_BASS, (1, -10, 10)), (LEFT_TRIM, (-0.5, 9.5, -0.0))):
            before = len(self.device.writes)
            for value in values:
                snapshot = await self.client.set_level(IDENTIFIER, target, value)
                self.assertEqual(snapshot.levels[target].value, value)
            self.assertEqual(len(self.device.writes), before + 2)
        self.assertEqual(self.device.writes[-1]["params"][0]["settings"][0]["value"], "0")

    async def test_invalid_acknowledgement_does_not_resend(self):
        for invalid in (
            {"id": True}, {"id": False}, {"id": "1"}, {"id": 1.0},
            {"error": None}, {"result": {}}, {"result": [False]}, {"result": [None, {}]},
        ):
            def corrupt(method, response):
                if method == "setSpeakerSettings":
                    response.data.update(invalid)
                return response

            self.device.intercept = corrupt
            self.device.replies["getSpeakerSettings"][0]["currentValue"] = "-0.5"
            before = len(self.device.writes)
            with self.subTest(invalid=invalid), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, 2)
            self.assertEqual(len(self.device.writes), before + 1)

    async def test_boolean_id_cannot_match_first_request(self):
        self.device.post = lambda *args, **kwargs: Response(
            {"id": True, "result": [{"status": "standby"}]}
        )
        with self.assertRaisesRegex(audio.SonyError, "Unexpected response"):
            await self.client.read()

    async def test_only_a_stale_original_value_allows_another_read(self):
        reads = 0

        def delayed(method, response):
            nonlocal reads
            if self.device.writes and method == "getSpeakerSettings":
                reads += 1
                if reads == 1:
                    response.data["result"][0][0]["currentValue"] = "-0.5"
            return response

        self.device.intercept = delayed
        snapshot = await self.client.set_level(IDENTIFIER, LEFT_TRIM, 2)
        self.assertEqual(snapshot.levels[LEFT_TRIM].value, 2)
        self.assertEqual(reads, 2)
        self.assertEqual(len(self.device.writes), 1)

    async def test_invalid_readback_cannot_be_hidden_by_a_later_good_reply(self):
        for fault in ("range", "removed", "disabled", "third_value", "wrong_device", "standby"):
            previous = len(self.device.writes)
            self.device.replies["getSpeakerSettings"][0]["currentValue"] = "-0.5"
            injected = False

            def once(method, response):
                nonlocal injected
                if not injected and len(self.device.writes) > previous:
                    if fault == "wrong_device" and method == "getSystemInformation":
                        response.data["result"][0]["macAddr"] = "00:00:5e:00:53:02"
                    elif fault == "standby" and method == "getPowerStatus":
                        response.data["result"][0]["status"] = "standby"
                    elif method == "getSpeakerSettings":
                        rows = response.data["result"][0]
                        if fault == "range":
                            rows[0]["candidate"][0]["min"] = -5
                        elif fault == "removed":
                            rows.pop(0)
                        elif fault == "disabled":
                            rows[0]["isAvailable"] = False
                        elif fault == "third_value":
                            rows[0]["currentValue"] = "1"
                    else:
                        return response
                    injected = True
                return response

            self.device.intercept = once
            with self.subTest(fault=fault), self.assertRaises(audio.SonyError):
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, 2)
            self.assertTrue(injected)
            self.assertEqual(len(self.device.writes), previous + 1)

    async def test_lost_response_never_resends_and_next_poll_recovers(self):
        for method in ("setSpeakerSettings", "getSpeakerSettings"):
            previous = len(self.device.writes)
            self.device.replies["getSpeakerSettings"][0]["currentValue"] = "-0.5"

            def fail(request, response):
                if request == method and len(self.device.writes) > previous:
                    raise TimeoutError("Connection lost")
                return response

            self.device.intercept = fail
            with self.subTest(method=method), self.assertRaises(TimeoutError):
                await self.client.set_level(IDENTIFIER, LEFT_TRIM, 1)
            self.device.intercept = None
            self.assertEqual((await self.client.read()).levels[LEFT_TRIM].value, 1)
            await self.client.set_level(IDENTIFIER, LEFT_TRIM, 1)
            self.assertEqual(len(self.device.writes), previous + 1)

    async def test_interleaved_reads_and_edits_are_whole_transactions(self):
        first, poll, second, identifier = await asyncio.gather(
            self.client.set_level(IDENTIFIER, LEFT_TRIM, 2),
            self.client.read(),
            self.client.set_level(IDENTIFIER, LEFT_TRIM, -2),
            self.client.identify(),
        )
        self.assertEqual(identifier, IDENTIFIER)
        self.assertEqual([s.levels[LEFT_TRIM].value for s in (first, poll, second)], [2, 2, -2])
        self.assertEqual(len(self.device.writes), 2)
        self.assertEqual(self.device.calls[-2:], ["getInterfaceInformation", "getSystemInformation"])

    async def test_cancelled_write_releases_lock_and_queued_edit_rechecks_state(self):
        received = asyncio.Event()

        class LostReply(Response):
            async def json(self, **kwargs):
                received.set()
                await asyncio.Event().wait()

        def pause(method, response):
            if method == "setSpeakerSettings":
                return LostReply(response.data)
            return response

        self.device.intercept = pause
        async with asyncio.timeout(3):
            first = asyncio.create_task(self.client.set_level(IDENTIFIER, LEFT_TRIM, 1))
            await received.wait()
            frozen = self.device.calls.copy()
            poll = asyncio.create_task(self.client.read())
            queued = asyncio.create_task(self.client.set_level(IDENTIFIER, LEFT_TRIM, 1))
            await asyncio.sleep(0)
            self.assertEqual(self.device.calls, frozen)
            self.device.intercept = None
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            self.assertEqual((await poll).levels[LEFT_TRIM].value, 1)
            self.assertEqual((await queued).levels[LEFT_TRIM].value, 1)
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

    async def test_poll_detects_a_replaced_receiver(self):
        self.assertEqual((await self.client.read(IDENTIFIER)).power, "active")
        self.device.replies["getSystemInformation"]["macAddr"] = "00:00:5e:00:53:02"
        with self.assertRaises(audio.WrongReceiver):
            await self.client.read(IDENTIFIER)
        self.assertFalse(self.device.writes)

    async def test_verified_poll_in_standby_keeps_single_read(self):
        self.device.replies["getPowerStatus"]["status"] = "standby"
        self.assertEqual((await self.client.read(IDENTIFIER)).levels, {})
        self.assertEqual(self.device.calls, ["getPowerStatus"])

    async def test_late_standby_blocks_pending_edits(self):
        for target in (LEFT_TRIM, FRONT_BASS):
            self.device.replies["getPowerStatus"]["status"] = "active"
            def switch_off(method, reply):
                if method == "getSystemInformation":
                    self.device.replies["getPowerStatus"]["status"] = "standby"
                return reply
            self.device.intercept = switch_off
            with self.subTest(target=target), self.assertRaisesRegex(audio.SonyError, "Power changed"):
                await self.client.set_level(IDENTIFIER, target, 2)
            self.assertFalse(self.device.writes)

    async def test_late_direct_change_blocks_pending_equalizer(self):
        def enable_direct(method, reply):
            if method == "getSystemInformation":
                self.device.replies["getSoundSettings"][0]["currentValue"] = "on"
            return reply
        self.device.intercept = enable_direct
        with self.assertRaisesRegex(audio.SonyError, "Pure Direct"):
            await self.client.set_level(IDENTIFIER, FRONT_BASS, 3)
        self.assertFalse(self.device.writes)

    async def test_malformed_replies_and_redirects(self):
        for response in (
            Response({"id": 1, "result": []}), Response(None, 302),
            Response({"id": 1, "result": [{"status": "active"}] * 2}),
            Response({"id": 1, "result": [None]}), Response(None),
        ):
            def malformed(method, actual):
                if response.data is not None:
                    response.data["id"] = actual.data["id"]
                return response

            self.device.intercept = malformed
            with self.subTest(reply=response.data), self.assertRaises(audio.SonyError):
                await self.client.read()


if __name__ == "__main__":
    unittest.main()
