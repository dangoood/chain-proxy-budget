# chain-proxy-budget

Estimate the latency and throughput budget of a chained-proxy route
(entry → relay → residential/region exit) before you deploy it.

Every extra hop in a chain costs round-trip time and caps throughput at
the slowest link. Feed in the hops you measured and get the total RTT,
estimated jitter, the bottleneck hop, each hop's share of the latency,
and the TCP window needed to fill the pipe.

Zero dependencies, Python 3.8+.

## Usage

One hop per line: `name rtt_ms mbps [jitter_ms]`

```text
# hops.txt
entry-hk   38    420    3
relay-sg   71    180    6
exit-home  145   55     12
```

```bash
python3 chain_proxy_budget.py hops.txt
python3 chain_proxy_budget.py hops.txt --target-rtt 200
cat hops.txt | python3 chain_proxy_budget.py - --json
```

Example output:

```text
chain proxy budget
----------------------------------------------------
entry-hk         rtt     38 ms (15.0%)     420 Mbps  jitter 3 ms
relay-sg         rtt     71 ms (28.0%)     180 Mbps  jitter 6 ms
exit-home        rtt    145 ms (57.1%)      55 Mbps  jitter 12 ms
----------------------------------------------------
total RTT        : 254 ms (est. jitter 14 ms)
bottleneck       : exit-home at 55 Mbps
slowest hop      : exit-home (145 ms)
TCP window to fill pipe: ~1705 KiB
target 200 ms: over by 54 ms — consider dropping or replacing the slowest hop
```

Notes:

- Jitter from independent hops is combined in quadrature (square root of
  the sum of squares), which matches how uncorrelated variation adds up.
- The TCP window figure is the bandwidth-delay product of the bottleneck
  link — a rough lower bound for socket buffers / window scaling.

## Tests

```bash
python3 -m unittest test_chain_proxy_budget -v
```
