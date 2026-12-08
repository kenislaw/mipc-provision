"""Count one camera in a pktmon tcpdump-style text file.

pktmon component capture logs one packet again at every stack layer.
Copies share a TCP sequence or an ICMP id and seq and land within a few
milliseconds. Counting raw lines multiplies the traffic.

The formatted file Windows writes is UTF-16.
"""

import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

HDR = re.compile(r"(\d{2}):(\d{2}):(\d{2})\.(\d{9}).*OriginalSize (\d+)")
FLOW = re.compile(
    r"(\d{1,3}(?:\.\d{1,3}){3})\.(\d+) > (\d{1,3}(?:\.\d{1,3}){3})\.(\d+):(.*)$"
)
ICMP = re.compile(
    r"(\d{1,3}(?:\.\d{1,3}){3}) > (\d{1,3}(?:\.\d{1,3}){3}): ICMP "
    r"(echo request|echo reply).*id (\d+), seq (\d+)"
)
FLAGS = re.compile(r"Flags \[([^\]]+)\]")
SEQ = re.compile(r"seq (\d+)(?::(\d+))?")
ACK = re.compile(r"ack (\d+)")
PAY = re.compile(r"length (\d+)\s*$")
DNS = re.compile(r"\b(?:A\?|AAAA\?|PTR\?|CNAME\?|HTTPS\?)\s+([A-Za-z0-9._-]+)")

WINDOW_US = 5000


@dataclass(frozen=True, slots=True)
class _Flow:
    src: str
    sport: str
    dst: str
    dport: str
    flags: str
    seq: str
    seq_end: str
    ack: str
    paylen: str


@dataclass(slots=True)
class _Record:
    ident: _Flow
    ts: int
    copies: int


def read_capture(path):
    raw = Path(path).read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8", "replace")


def _us(h, minute, sec, frac):
    return (
        int(h) * 3600000000
        + int(minute) * 60000000
        + int(sec) * 1000000
        + int(frac) // 1000
    )


def _events(text, camera_ip):
    pending = None
    for line in text.splitlines():
        hdr = HDR.search(line)
        if hdr and "OriginalSize" in line:
            pending = _us(*hdr.groups()[:4])
            continue
        if pending is None or camera_ip not in line:
            continue
        body = line.strip()
        icmp = ICMP.search(body)
        if icmp:
            src, dst, kind, ident, seq = icmp.groups()
            if camera_ip in (src, dst):
                yield ("icmp", pending, (src, dst, kind, ident, seq), body)
            pending = None
            continue
        flow = FLOW.search(body)
        if flow:
            src, sport, dst, dport, rest = flow.groups()
            if camera_ip not in (src, dst):
                pending = None
                continue
            flags = FLAGS.search(rest)
            seq = SEQ.search(rest)
            ack = ACK.search(rest)
            pay = PAY.search(rest)
            yield (
                "tcp",
                pending,
                _Flow(
                    src,
                    sport,
                    dst,
                    dport,
                    flags.group(1) if flags else "",
                    seq.group(1) if seq else "",
                    seq.group(2) if seq and seq.group(2) else "",
                    ack.group(1) if ack else "",
                    pay.group(1) if pay else "0",
                ),
                rest,
            )
        pending = None


class _Summary(TypedDict):
    icmp: Counter[tuple[str, str, str]]
    flows: Counter[tuple[str, str, str, str, str, str]]
    payload_bytes: Counter[tuple[str, str, str]]
    syn: int
    inbound_packets: int
    dns: Counter[str]
    tcp_packets: int


def summarize(
    text: str,
    camera_ip: str,
    window_us: int = WINDOW_US,
) -> _Summary:
    icmp: set[tuple[str, str, str, str, str]] = set()
    tcp: list[_Record] = []
    # Copies of two packets can interleave (A, B, A, B), so each packet is
    # matched against the last time its own identity was seen, not only
    # against the previous record.
    last: dict[_Flow, _Record] = {}
    dns: Counter[str] = Counter()

    def take_names(rest: str) -> None:
        # The DNS patterns all contain "?". Other lines can skip the scan.
        if "?" not in rest:
            return
        for name in DNS.findall(rest):
            dns[name.rstrip(".")] += 1

    for kind, ts, ident, rest in _events(text, camera_ip):
        if kind == "icmp":
            if ident not in icmp:
                take_names(rest)
                icmp.add(ident)
            continue
        seen = last.get(ident)
        if seen is not None and 0 <= ts - seen.ts <= window_us:
            seen.ts = ts
            seen.copies += 1
            continue
        take_names(rest)
        record = _Record(ident, ts, 1)
        tcp.append(record)
        last[ident] = record

    icmp_counts: Counter[tuple[str, str, str]] = Counter(
        (src, dst, kind) for src, dst, kind, _, _ in icmp
    )
    flows: Counter[tuple[str, str, str, str, str, str]] = Counter()
    payload: Counter[tuple[str, str, str]] = Counter()
    syn = 0
    inbound = 0
    for record in tcp:
        flow = record.ident
        nbytes = int(flow.paylen)
        if flow.seq_end and flow.seq:
            nbytes = int(flow.seq_end) - int(flow.seq)
        key = (
            flow.src,
            flow.sport,
            flow.dst,
            flow.dport,
            flow.flags,
            str(nbytes),
        )
        flows[key] += 1
        if flow.src == camera_ip:
            payload[("out", flow.dst, flow.dport)] += nbytes
        else:
            inbound += 1
            payload[("in", flow.src, flow.sport)] += nbytes
        if "S" in flow.flags:
            syn += 1
    return {
        "icmp": icmp_counts,
        "flows": flows,
        "payload_bytes": payload,
        "syn": syn,
        "inbound_packets": inbound,
        "dns": dns,
        "tcp_packets": len(tcp),
    }


def format_report(summary: _Summary) -> str:
    lines = [
        "tcp_packets %d" % summary["tcp_packets"],
        "syn %d" % summary["syn"],
        "inbound_packets %d" % summary["inbound_packets"],
    ]
    for (src, dst, kind), n in sorted(summary["icmp"].items()):
        lines.append("icmp %s -> %s %s %d" % (src, dst, kind, n))
    for key, n in summary["flows"].most_common():
        src, sport, dst, dport, flags, nbytes = key
        lines.append(
            "%s %s:%s -> %s:%s flags %s payload %s packets %d"
            % (
                "tcp" if flags else "udp",
                src,
                sport,
                dst,
                dport,
                flags or "-",
                nbytes,
                n,
            )
        )
    names = ",".join(name for name, _n in summary["dns"].most_common(40))
    lines.append("dns %s" % names)
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 4:
        print("usage: pktmon_summary.py CAMERA_IP CAPTURE.txt OUT.txt", file=sys.stderr)
        return 2
    camera_ip, src, dest = argv[1], argv[2], argv[3]
    report = format_report(summarize(read_capture(src), camera_ip))
    Path(dest).write_text(report, encoding="ascii", errors="replace")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
