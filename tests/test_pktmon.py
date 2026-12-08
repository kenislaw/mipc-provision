import tempfile
import unittest
from pathlib import Path

from mipc_provision.pktmon_summary import format_report, read_capture, summarize

CAM = "192.168.137.15"
PEER = "10.1.2.3"


def hdr(ts, size=74):
    return (
        "[10]0004.670C::2026-12-05 %s [Microsoft-Windows-PktMon] "
        "OriginalSize %d, LoggedSize %d" % (ts, size, size)
    )


def sample():
    lines = [
        hdr("17:04:46.501545100", 74),
        "\t%s.59351 > %s.3001: Flags [P.], seq 100:292, ack 50, win 100, length 192" % (CAM, PEER),
        hdr("17:04:46.501576800", 54),
        "\t%s.59351 > %s.3001: Flags [P.], seq 100:292, ack 50, win 100, length 192" % (CAM, PEER),
        hdr("17:04:46.600000000", 54),
        "\t%s.59351 > %s.3001: Flags [.], ack 50, win 100, length 0" % (CAM, PEER),
        hdr("17:04:46.603000000", 54),
        "\t%s.59351 > %s.3001: Flags [.], ack 50, win 100, length 0" % (CAM, PEER),
        hdr("17:04:46.610000000", 54),
        "\t%s.59351 > %s.3001: Flags [.], ack 50, win 100, length 0" % (CAM, PEER),
        hdr("17:04:47.559280500", 118),
        "\t%s > 192.168.137.1: ICMP echo request, id 2590, seq 0, length 64" % CAM,
        hdr("17:04:47.559290700", 84),
        "\t%s > 192.168.137.1: ICMP echo request, id 2590, seq 0, length 64" % CAM,
        hdr("17:04:48.559280500", 118),
        "\t%s > 192.168.137.1: ICMP echo request, id 2590, seq 1, length 64" % CAM,
        hdr("17:04:49.100000000", 54),
        "\t%s.3001 > %s.59351: Flags [.], ack 292, win 100, length 0" % (PEER, CAM),
        hdr("17:04:50.100000000", 80),
        "\t%s.12345 > 192.168.137.1.53: 1+ A? camera.example. (30)" % CAM,
        hdr("17:04:50.100040000", 80),
        "\t%s.12345 > 192.168.137.1.53: 1+ A? camera.example. (30)" % CAM,
    ]
    return "\n".join(lines) + "\n"


class PktmonTests(unittest.TestCase):
    def test_stack_copies_count_once(self):
        got = summarize(sample(), CAM)
        pushes = [
            n for key, n in got["flows"].items()
            if key[4] == "P." and key[3] == "3001"
        ]
        self.assertEqual(pushes, [1])
        self.assertEqual(got["payload_bytes"][("out", PEER, "3001")], 192)
        self.assertEqual(got["icmp"][(CAM, "192.168.137.1", "echo request")], 2)
        self.assertEqual(got["inbound_packets"], 1)
        self.assertEqual(got["dns"]["camera.example"], 1)
        self.assertEqual(got["syn"], 0)

    def test_ack_window_is_five_milliseconds(self):
        got = summarize(sample(), CAM)
        acks = [
            n for key, n in got["flows"].items()
            if key[4] == "." and key[3] == "3001" and key[0] == CAM
        ]
        self.assertEqual(acks, [2])

    def test_report_has_no_packet_text(self):
        report = format_report(summarize(sample(), CAM))
        self.assertNotIn("win 100", report)
        self.assertNotIn("seq 100", report)
        self.assertIn("payload 192 packets 1", report)

    def test_interleaved_copies_count_once(self) -> None:
        a = (
            f"\t{CAM}.59351 > {PEER}.3001: Flags [P.], "
            "seq 100:196, ack 50, win 100, length 96"
        )
        b = (
            f"\t{CAM}.59352 > {PEER}.3001: Flags [P.], "
            "seq 700:796, ack 9, win 100, length 96"
        )
        text = "\n".join([
            hdr("17:04:46.501000000"), a,
            hdr("17:04:46.501100000"), b,
            hdr("17:04:46.501200000"), a,
            hdr("17:04:46.501300000"), b,
        ]) + "\n"
        got = summarize(text, CAM)
        self.assertEqual(got["tcp_packets"], 2)
        self.assertEqual(got["payload_bytes"][("out", PEER, "3001")], 192)

    def test_a_backwards_clock_is_a_new_packet(self) -> None:
        line = (
            f"\t{CAM}.59351 > {PEER}.3001: Flags [P.], "
            "seq 100:196, ack 50, win 100, length 96"
        )
        text = "\n".join([
            hdr("23:59:59.999000000"), line,
            hdr("00:00:00.001000000"), line,
        ]) + "\n"
        got = summarize(text, CAM)
        self.assertEqual(got["tcp_packets"], 2)

    def test_udp_is_not_called_tcp(self) -> None:
        report = format_report(summarize(sample(), CAM))
        self.assertIn(f"udp {CAM}:12345 -> 192.168.137.1:53", report)
        self.assertIn(f"tcp {CAM}:59351 -> {PEER}:3001", report)

    def test_utf16_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cap.txt"
            path.write_bytes(sample().encode("utf-16"))
            got = summarize(read_capture(path), CAM)
        self.assertEqual(got["payload_bytes"][("out", PEER, "3001")], 192)


if __name__ == "__main__":
    unittest.main()
