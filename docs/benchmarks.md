# Benchmarks

`benchmarks/run_gateway_bench.py` measures gateway overhead with a deterministic local mock upstream. It compares three modes:

- `baseline_pass_through` — minimal OpenAI-compatible client call through the same HTTP client against the mock upstream, with no compliance pipeline.
- `full_compliance` — `POST /api/v1/chat/completions` through the complete in-process pipeline (classification, reversible PII shield, deterministic upstream, transparency, hash-chained audit persistence in SQLite).
- `streaming` — the same request with `stream: true`, consuming the full SSE response including `[DONE]`.

The harness runs in-process through httpx `ASGITransport` and the upstream is served by `httpx.MockTransport`. Requests are sequential from a single client. These numbers show framework and pipeline overhead only; they exclude real network latency, model inference time, TLS, reverse proxies and multi-worker uvicorn effects.

## Reproduce

```bash
.venv/bin/python benchmarks/run_gateway_bench.py --iterations 150 --warmup 20 --json /tmp/aih_bench.json
```

## Measurement context

- Date: 2027-01-01 (UTC)
- Machine: Apple M2, 8 logical CPUs, arm64
- OS: macOS 27.3 (`macOS-27.3-arm64-arm-64bit`)
- Python: CPython 3.12.4
- Policy: repository `config.yaml` with temporary SQLite database, rate limiting disabled for the benchmark, deterministic mock upstream (fixed reply, fixed token usage)
- Iterations: 150 measured requests per mode after 20 warmup requests per mode
- Script: `benchmarks/run_gateway_bench.py` (JSON report written with `--json`)

## Results (verbatim from the local run)

| Mode | Iterations | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Requests/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 150 | 0.163 | 0.064 | 0.1 | 0.316 | 6114.87 |
| `full_compliance` | 150 | 1.488 | 1.469 | 1.627 | 1.907 | 671.9 |
| `streaming` | 150 | 1.671 | 1.653 | 1.803 | 1.898 | 598.27 |

Minimum/maximum values from the same run:

| Mode | Min (ms) | Max (ms) | Total seconds |
| --- | ---: | ---: | ---: |
| `baseline_pass_through` | 0.061 | 14.14 | 0.0245 |
| `full_compliance` | 1.352 | 2.273 | 0.2232 |
| `streaming` | 1.534 | 2.114 | 0.2507 |

## Interpretation

- The increment over baseline (about 1.4 ms at p50 in this run) is the cost of the local compliance pipeline: classifier evaluation, PII redaction with restoration, disclosure construction and one SQLite audit append per request. Streaming adds the SSE framing, chunk merging and placeholder-safe restoration pass (about 0.2 ms at p50 here).
- The mock upstream returns fixed small payloads; real deployments are dominated by model latency. The gateway overhead is negligible compared with typical LLM response times.
- Percentiles use nearest-rank on sorted durations. Results vary with machine load, filesystem speed and Python version.
- With PostgreSQL and a separate audit worker, audit append cost changes; measure in your own environment with the same script pointed at your configuration if you need capacity planning numbers.
- No prompt or PII data enters metric labels; metric overhead is included in all compliance-mode numbers.
