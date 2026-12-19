# Performance

On this benchmark machine, modern-di resolves a cached dependency in 140 ns by type,
completes a request with async cleanup in 1.61 µs, and resolves a branched checkout graph
with synchronous cleanup in 1.69 µs. dependency-injector, that-depends and wireup have faster
warm singleton lookups. The differences between modern-di, Dishka and wireup on request
work are small in absolute terms.

Measured on December 19, 2026, using an Apple M2, macOS 26.6.2 and CPython 3.14.7 (GIL).
All five packages were installed from PyPI.

| Package | Version |
|---|---|
| modern-di | 4.3.2 |
| Dishka | 1.10.1 |
| dependency-injector | 4.49.1 |
| wireup | 2.14.0 |
| that-depends | 4.4.0 |

## Results

![Four horizontal bar charts comparing warm singleton lookup, request lifecycle, checkout graph and cold initialization across the five frameworks. Lower latency is better.](../assets/benchmark-latency.svg)

Each time is the median across five suite runs. The ratio in brackets divides modern-di's
time by the rival's time within each run, then takes the median of those ratios.
A value below 1.0 indicates lower latency for modern-di. The percentage is the interquartile
range (IQR) relative to the median. Cold initialization is reported in absolute times because
the libraries perform different setup work.

### At a glance

| Scenario | vs dependency-injector | vs that-depends | vs dishka | vs wireup |
|---|---|---|---|---|
| C1 transient | 2.5x faster | 1.8x faster | 1.4x faster | 1.3x faster |
| C2 warm singleton | 2.2x slower | 1.7x slower | 1.7x faster | 1.4x slower |
| C3 deep chain (6) | 3.9x faster | 2.7x faster | 1.2x faster | 1.7x faster |
| C4 request lifecycle | 66x faster | 8.3x faster | 1.3x faster | 1.2x faster |
| C6 context | 4.8x faster | 3.8x faster | 1.5x faster | 1.2x faster |
| C7 checkout | 13x faster | 7.8x faster | 1.2x faster | 1.1x faster |

### By-reference resolution

| Scenario | modern-di | vs dependency-injector | vs that-depends |
|---|---|---|---|
| C1 transient | 245 ns ±1.7% | 604 ns (**0.41** ±2.8%) | 435 ns (**0.56** ±1.4%) |
| C2 warm singleton | 146 ns ±3.1% | 66 ns (2.16 ±5.5%) | 86 ns (1.70 ±3.3%) |
| C3 deep chain (6) | 561 ns ±1.4% | 2.17 µs (**0.26** ±11.6%) | 1.49 µs (**0.38** ±0.7%) |

_Across-run IQR of each side's own median (5 runs): modern-di ≤3.1%, rivals ≤14.7%. The ± on each ratio cell is a different quantity: the spread of the paired per-run ratios._

### By-type resolution

| Scenario | modern-di | vs dishka | vs wireup |
|---|---|---|---|
| C1 transient | 242 ns ±1.2% | 345 ns (**0.69** ±3.1%) | 304 ns (**0.79** ±2.7%) |
| C2 warm singleton | 140 ns ±0.5% | 236 ns (**0.59** ±0.5%) | 101 ns (1.40 ±1.0%) |
| C3 deep chain (6) | 553 ns ±0.4% | 645 ns (**0.85** ±0.6%) | 918 ns (**0.60** ±1.7%) |

_Across-run IQR of each side's own median (5 runs): modern-di ≤1.2%, rivals ≤5.8%. The ± on each ratio cell is a different quantity: the spread of the paired per-run ratios._

### Request lifecycle (batched, published per request)

| Scenario | modern-di | vs dependency-injector | vs that-depends | vs dishka | vs wireup |
|---|---|---|---|---|---|
| C4 request lifecycle | 1.61 µs ±0.5% | 109.16 µs (**0.02** ±2.5%) | 13.45 µs (**0.12** ±3.5%) | 2.11 µs (**0.77** ±0.8%) | 1.99 µs (**0.80** ±2.3%) |

_Across-run IQR of each side's own median (5 runs): modern-di ≤0.5%, rivals ≤5.3%. The ± on each ratio cell is a different quantity: the spread of the paired per-run ratios._

### Per-request context

| Scenario | modern-di | vs dependency-injector | vs that-depends | vs dishka | vs wireup |
|---|---|---|---|---|---|
| C6 context | 820 ns ±5.5% | 4.04 µs (**0.21** ±4.1%) | 3.02 µs (**0.27** ±2.2%) | 1.23 µs (**0.67** ±3.9%) | 952 ns (**0.87** ±1.6%) |

_Across-run IQR of each side's own median (5 runs): modern-di ≤5.5%, rivals ≤5.1%. The ± on each ratio cell is a different quantity: the spread of the paired per-run ratios._

### Checkout graph

| Scenario | modern-di | vs dependency-injector | vs that-depends | vs dishka | vs wireup |
|---|---|---|---|---|---|
| C7 checkout | 1.69 µs ±2.4% | 21.20 µs (**0.08** ±3.4%) | 13.26 µs (**0.13** ±2.3%) | 1.96 µs (**0.86** ±3.6%) | 1.82 µs (**0.93** ±1.9%) |

_Across-run IQR of each side's own median (5 runs): modern-di ≤2.4%, rivals ≤6.1%. The ± on each ratio cell is a different quantity: the spread of the paired per-run ratios._

### Cold initialization

| Framework | C5 build and first resolve | IQR / median |
|---|---:|---:|
| modern-di | 187.18 µs | 3.3% |
| dependency-injector | 157.51 µs | 2.5% |
| that-depends | 10.44 µs | 2.5% |
| dishka | 1179.71 µs | 10.1% |
| wireup | 1142.14 µs | 3.8% |

## What each scenario measures

| ID | Scenario |
|---|---|
| C1 | Construct a fresh service and its single dependency |
| C2 | Look up a warm singleton |
| C3 | Resolve an uncached chain of six objects |
| C4 | Enter a request scope, resolve a cached connection, close with an async finalizer |
| C5 | Register a fresh six-node graph, initialize and resolve once |
| C6 | Supply a request value and resolve a transient handler using a shared application dependency |
| C7 | Enter a request scope, resolve checkout and close its unit of work |

C7 models a small application graph. Settings and a client are shared across requests.
Two fresh repositories share one unit of work inside the request, and the checkout service
depends on both repositories and settings. The constructors and cleanup are shared across all
five implementations. The benchmark checks that the unit of work is shared within a request,
fresh across requests and closed on exit.

## Caveats

- The results measure local DI overhead with trivial constructors and no external I/O.
  They do not measure HTTP throughput or latency in an application with a database.
- C4 includes async scope entry and cleanup. modern-di resolves synchronously, while the
  other libraries await resource resolution. All finalizers simply mark the connection closed.
  The batch includes one event-loop entry for 100 requests.
- dependency-injector uses sequential resource reset in C4 and C7. This measures resource
  lifecycle cost without concurrent request isolation.
- C5 creates a fresh graph in a warmed Python process and includes fresh provider registration and first resolution. modern-di
  explicitly validates the graph, while Dishka and wireup validate during container construction.
  dependency-injector instantiates a fresh declarative container; that-depends constructs linked
  providers without a separate container. The registration decorators for wireup run before timing.
- The libraries use their default locking settings. For example, Dishka locks synchronous
  lookup by default and allows `lock_factory=None` for single-threaded use.
- C1-C3 match lookup APIs: modern-di uses by type with Dishka and wireup, and by reference
  with dependency-injector and that-depends. C4 and C6 use by reference, and C5 and C7 use by type.
- Five runs on one machine cannot establish that small differences persist across Python versions,
  platforms or application workloads. Read the IQR alongside the ratios.

## Why modern-di is fast here

Each `Factory` gets a resolver generated from a source template for its shape, so a resolve runs
one Python frame per node and calls its dependencies' resolvers directly. Overrides are compiled
into the resolvers, so the hot path never checks an overrides registry, and `Container.resolve`
caches type → resolver, which is why resolving by type costs no more than by reference. Request
scopes are cheap to build and close: a child container holds its cache and context in its own slots,
and the only lock it allocates belongs to a cached factory on its first resolve.
[ADR 0001](https://github.com/modern-python/modern-di/blob/main/docs/adr/0001-resolver-hot-path-generated-source.md)
records the generated-source design, and [Performance history](../dev/performance-history.md) lists
every change behind these numbers with its measured effect.

## Reproduce it yourself

The isolated comparative project has a committed lockfile and the report defaults to Python 3.14.7. The run command uses the published
modern-di release, so a checkout of the benchmark code suffices.

```bash
git clone https://github.com/modern-python/modern-di
cd modern-di
uv run python benchmarks/report.py --runs 5 --json-dir /tmp/di-runs
```

Regenerate the tables and chart from the [five archived runs](https://github.com/modern-python/modern-di/tree/main/benchmarks/comparative/results/2026-12-19):

```bash
uv run python benchmarks/report.py --from-json benchmarks/comparative/results/2026-12-19/run-*.json
uv run python -m benchmarks.comparative.chart --output /tmp/latency.svg benchmarks/comparative/results/2026-12-19/run-*.json
```

The archive contains per-round timing samples, summary statistics and machine details. The
[benchmark README](https://github.com/modern-python/modern-di/blob/main/benchmarks/README.md)
documents the exact timing shape and setup for each framework.

## See also

- [Comparison](comparison.md): how modern-di compares on features.
- [Design decisions](design-decisions.md): why resolution is sync-only.
- [Performance history](../dev/performance-history.md): each optimization and what it measured.
- [`benchmarks/README.md`](https://github.com/modern-python/modern-di/blob/main/benchmarks/README.md): method, per-framework code and the guard tier.
