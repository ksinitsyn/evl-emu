"""Behaviour of the bridge's translation layer. No serial port or network."""
import importlib.util
import logging
import pathlib
import queue
import sys
import types
import unittest
from unittest import mock

sys.modules.setdefault("serial", types.ModuleType("serial"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from codes import redact

spec = importlib.util.spec_from_file_location("evl", pathlib.Path(__file__).with_name("evl-emu.py"))
evl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evl)
evl.logger = logging.getLogger("evl-emu")


class Feed:
    """A queue that stops the handler loop once it has been drained."""
    def __init__(self, *items):
        self.items = list(items)

    def get(self, *args):
        if not self.items:
            raise KeyboardInterrupt
        return self.items.pop(0)


class Value:
    def __init__(self, value="0"):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def drain(q):
    out = []
    while not q.empty():
        out.append(q.get())
    return out


def zone_list():
    return [evl.dsc_zone(zone=i) for i in range(64)]


def from_client(message, part="0", zones=None):
    net, ser = queue.Queue(), queue.Queue()
    with mock.patch("time.sleep"):
        evl.msghandler_evl(Feed(message), net, ser, zones or zone_list(), Value(part))
    return drain(net), drain(ser)


def from_panel(message):
    ser, net, zones, part = queue.Queue(), queue.Queue(), zone_list(), Value()
    evl.msghandler_dsc(Feed(message), ser, net, zones, part)
    return drain(net), zones, part


class FramingTests(unittest.TestCase):
    def test_checksum_and_terminator(self):
        self.assertEqual(evl.dsc_send("000"), "00090\r\n")


class PanelMessageTests(unittest.TestCase):
    def test_messages_are_relayed_and_zone_state_tracked(self):
        out, zones, _ = from_panel("609009")
        self.assertEqual(out, [evl.dsc_send("609009")])
        self.assertEqual(zones[8].getTimer(), "FFFF")
        self.assertNotEqual(zones[7].getTimer(), "FFFF")

    def test_code_request_remembers_the_partition(self):
        self.assertEqual(from_panel("90014")[2].get(), "1")


class ClientCommandTests(unittest.TestCase):
    def test_disarm_pads_a_four_digit_code(self):
        out, sent = from_client("040" "1" "4321")
        self.assertEqual(out, [evl.dsc_send("500040")])
        self.assertEqual(sent, [evl.dsc_send("040" "1" "432100")])

    def test_code_send_is_prefixed_with_the_waiting_partition(self):
        self.assertEqual(from_client("2004321", part="1")[1], [evl.dsc_send("20014321")])

    def test_stay_arm_is_remapped_to_zero_entry(self):
        self.assertEqual(from_client("0311")[1], [evl.dsc_send("0321")])

    def test_poll_is_passed_through_without_a_local_ack(self):
        self.assertEqual(from_client("000"), ([], [evl.dsc_send("000")]))

    def test_key_string_becomes_wrapped_key_presses(self):
        sent = from_client("071" "1" "*9")[1]
        self.assertEqual(sent, [evl.dsc_send(m) for m in ("0581", "070*", "070^", "0709", "070^", "0580")])

    def test_timer_dump_covers_every_zone(self):
        out = from_client("008")[0]
        self.assertEqual(out[1][:3], "615")
        self.assertEqual(len(out[1]), 3 + 64 * 4 + 2 + 2)


class LogRedactionTests(unittest.TestCase):
    def test_messages_carrying_codes_are_masked(self):
        for message in ("005secret", "0331432100", "0401432100", "0704", "07114321", "2004321"):
            with self.subTest(message=message):
                self.assertEqual(redact(message), message[:3] + "***")

    def test_other_messages_are_left_alone(self):
        self.assertEqual(redact("609009"), "609009")

    def test_no_code_reaches_the_log(self):
        with self.assertLogs("evl-emu", logging.DEBUG) as logs:
            from_client("07114321")
            from_client("0401" "4321")
            from_client("2004321")
        self.assertNotIn("4321", "\n".join(logs.output))


class SerialPortTests(unittest.TestCase):
    def test_environment_wins(self):
        self.assertEqual(evl.serial_port({"EVL_SERIAL_PORT": "/dev/x"}, lambda p: True), "/dev/x")

    def test_named_device_preferred_else_usb_adapter(self):
        self.assertEqual(evl.serial_port({}, lambda p: True), "/dev/it100")
        self.assertEqual(evl.serial_port({}, lambda p: False), "/dev/ttyUSB0")


if __name__ == "__main__":
    unittest.main()
