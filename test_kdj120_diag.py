"""Tests for the read-only adapter probe."""

import unittest

import kdj120_diag


class FakeSerial:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.writes = []
        self.closed = False

    def read(self, size=1):
        return self.chunks.pop(0) if self.chunks else b""

    def write(self, data):
        self.writes.append(data)
        return len(data)

    def flush(self):
        pass

    def close(self):
        self.closed = True


class ProbeTests(unittest.TestCase):
    def test_sends_only_cr_and_ati_and_handles_fragmented_prompt(self):
        port = FakeSerial([b"\r", b"\r", b">", b"ATI\rELM327 v1.4b", b"\r>"])
        records = []

        result = kdj120_diag.run_probe(port, timeout_seconds=0.01, output=records.append)

        self.assertEqual(port.writes, [b"\r", b"ATI\r"])
        self.assertTrue(port.closed)
        self.assertEqual(result.status, "ascii_with_prompt")
        self.assertEqual(result.wake_status, "ascii_with_prompt")
        self.assertEqual(result.identity_status, "ascii_with_prompt")
        self.assertIn("ELM327 v1.4b", result.response_ascii)
        self.assertTrue(all('"timestamp_utc"' in record for record in records))
        self.assertTrue(any('"hex"' in record for record in records))

    def test_empty_reply_is_reported_as_timeout_evidence(self):
        port = FakeSerial([])

        result = kdj120_diag.run_probe(port, timeout_seconds=0.001, output=lambda _: None)

        self.assertEqual(result.status, "empty_response")
        self.assertEqual(result.response_hex, "")
        self.assertTrue(port.closed)

    def test_non_ascii_reply_is_preserved_and_flagged(self):
        port = FakeSerial([b"\xff>", b"\xff\xfe>"])

        result = kdj120_diag.run_probe(port, timeout_seconds=0.01, output=lambda _: None)

        self.assertEqual(result.status, "non_ascii_response")
        self.assertEqual(result.response_hex, "ff fe 3e")
        self.assertIn("\\xff", result.response_ascii)

    def test_invalid_timeout_is_rejected_before_io(self):
        port = FakeSerial([])

        with self.assertRaises(ValueError):
            kdj120_diag.run_probe(port, timeout_seconds=0)
        self.assertFalse(port.closed)

    def test_identifies_expected_usb_vendor_and_product(self):
        class FakePort:
            device = "/dev/ttyUSB7"
            description = "OBDLink SX"
            manufacturer = "ScanTool.net LLC"
            product = "OBDLink SX"
            serial_number = "test-serial"
            vid = 0x0403
            pid = 0x6015
            hwid = "USB VID:PID=0403:6015"

        class FakePortEnumerator:
            @staticmethod
            def comports():
                return [FakePort()]

        original = kdj120_diag.list_ports
        kdj120_diag.list_ports = FakePortEnumerator
        try:
            result = kdj120_diag.discover_ports()
        finally:
            kdj120_diag.list_ports = original

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].device, "/dev/ttyUSB7")
        self.assertTrue(result[0].likely_obdlink_sx)

    def test_watch_reports_connect_and_disconnect(self):
        port = kdj120_diag.PortInfo(
            device="/dev/ttyUSB7",
            description="OBDLink SX",
            manufacturer="ScanTool.net LLC",
            product="OBDLink SX",
            serial_number="test-serial",
            vid=0x0403,
            pid=0x6015,
            hwid="USB VID:PID=0403:6015",
            likely_obdlink_sx=True,
        )
        snapshots = iter([[port], []])
        records = []

        def stop_after_disconnect(_interval):
            if len(records) == 2:
                raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            kdj120_diag.watch_ports(
                interval_seconds=0.01,
                output=records.append,
                sleep=stop_after_disconnect,
                enumerate_ports=lambda: next(snapshots),
            )

        self.assertIn('"event": "connected"', records[0])
        self.assertIn('"event": "disconnected"', records[1])


if __name__ == "__main__":
    unittest.main()
