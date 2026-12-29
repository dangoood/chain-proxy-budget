#!/usr/bin/env python3
"""Estimate the latency / throughput budget of a chained-proxy route.

Chain (relay) proxies are popular for combining a fast entry node with a
residential or region-specific exit, but every extra hop costs round-trip
time and caps throughput at the slowest link. This zero-dependency CLI
takes the hops you measured yourself and reports the total budget, the
bottleneck hop, and what dropping each hop would save.

Input is one hop per line, from a file or stdin:

    # name  rtt_ms  mbps  [jitter_ms]
    entry-hk   38    420    3
    relay-sg   71    180    6
    exit-home  145   55     12

Usage:
    python3 chain_proxy_budget.py hops.txt
    python3 chain_proxy_budget.py hops.txt --target-rtt 200 --json
    cat hops.txt | python3 chain_proxy_budget.py -
"""

import argparse
import json
import sys
from dataclasses import dataclass


@dataclass
class Hop:
    name: str
    rtt_ms: float
    mbps: float
    jitter_ms: float = 0.0


def parse_hops(text):
    hops = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        if len(parts) not in (3, 4):
            raise ValueError(
                f"line {lineno}: expected 'name rtt_ms mbps [jitter_ms]', got {raw!r}"
            )
        try:
            rtt, mbps = float(parts[1]), float(parts[2])
            jitter = float(parts[3]) if len(parts) == 4 else 0.0
        except ValueError:
            raise ValueError(f"line {lineno}: rtt/mbps/jitter must be numbers") from None
        if rtt < 0 or mbps <= 0 or jitter < 0:
            raise ValueError(f"line {lineno}: rtt/jitter >= 0 and mbps > 0 required")
        hops.append(Hop(parts[0], rtt, mbps, jitter))
    if not hops:
        raise ValueError("no hops found")
    return hops


def summarise(hops, target_rtt=None):
    total_rtt = sum(h.rtt_ms for h in hops)
    # Jitter from independent hops adds in quadrature, not linearly.
    total_jitter = sum(h.jitter_ms ** 2 for h in hops) ** 0.5
    bottleneck = min(hops, key=lambda h: h.mbps)
    slowest = max(hops, key=lambda h: h.rtt_ms)
    report = {
        "hops": [
            {
                "name": h.name,
                "rtt_ms": h.rtt_ms,
                "mbps": h.mbps,
                "jitter_ms": h.jitter_ms,
                "rtt_share_pct": round(100 * h.rtt_ms / total_rtt, 1) if total_rtt else 0.0,
                "drop_saves_ms": h.rtt_ms,
            }
            for h in hops
        ],
        "total_rtt_ms": round(total_rtt, 1),
        "estimated_jitter_ms": round(total_jitter, 1),
        "bottleneck": {"name": bottleneck.name, "mbps": bottleneck.mbps},
        "slowest_hop": {"name": slowest.name, "rtt_ms": slowest.rtt_ms},
        # Rough TCP window needed to fill the bottleneck pipe at this RTT.
        "suggested_tcp_window_kb": round(bottleneck.mbps * 1e6 / 8 * total_rtt / 1000 / 1024),
    }
    if target_rtt is not None:
        report["target_rtt_ms"] = target_rtt
        report["over_budget_ms"] = round(max(0.0, total_rtt - target_rtt), 1)
        report["within_target"] = total_rtt <= target_rtt
    return report


def render(report):
    lines = ["chain proxy budget", "-" * 52]
    for h in report["hops"]:
        lines.append(
            f"{h['name']:<16} rtt {h['rtt_ms']:>6.0f} ms "
            f"({h['rtt_share_pct']:>4.1f}%)  {h['mbps']:>6.0f} Mbps  "
            f"jitter {h['jitter_ms']:.0f} ms"
        )
    lines += [
        "-" * 52,
        f"total RTT        : {report['total_rtt_ms']:.0f} ms "
        f"(est. jitter {report['estimated_jitter_ms']:.0f} ms)",
        f"bottleneck       : {report['bottleneck']['name']} "
        f"at {report['bottleneck']['mbps']:.0f} Mbps",
        f"slowest hop      : {report['slowest_hop']['name']} "
        f"({report['slowest_hop']['rtt_ms']:.0f} ms)",
        f"TCP window to fill pipe: ~{report['suggested_tcp_window_kb']} KiB",
    ]
    if "target_rtt_ms" in report:
        if report["within_target"]:
            lines.append(f"target {report['target_rtt_ms']:.0f} ms: within budget")
        else:
            lines.append(
                f"target {report['target_rtt_ms']:.0f} ms: "
                f"over by {report['over_budget_ms']:.0f} ms — "
                "consider dropping or replacing the slowest hop"
            )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="hop list file, or - for stdin")
    ap.add_argument("--target-rtt", type=float, default=None,
                    help="latency budget in ms to check against")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    try:
        report = summarise(parse_hops(text), args.target_rtt)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
