# Comparative benchmark research

## Versions and APIs

The PyPI release metadata queried for this audit identifies the following stable versions. Pin released packages for a comparison of publicly available software, or explicitly identify the Git revision if testing the working tree instead of a release.

| Package | Version | Primary source |
| --- | --- | --- |
| modern-di | 4.3.2 | [PyPI metadata](https://pypi.org/pypi/modern-di/json) |
| Dishka | 1.10.1 | [PyPI metadata](https://pypi.org/pypi/dishka/json) |
| dependency-injector | 4.49.1 | [PyPI metadata](https://pypi.org/pypi/dependency-injector/json) |
| Wireup | 2.14.0 | [PyPI metadata](https://pypi.org/pypi/wireup/json) |
| that-depends | 4.4.0 | [PyPI metadata](https://pypi.org/pypi/that-depends/json) |

- Dishka supports cached providers by default, uncached providers via `cache=False`, nested scopes and typed container lookup. [Official documentation](https://dishka.readthedocs.io/en/stable/).
- dependency-injector resolves by provider reference. A `Factory` constructs each time, while `Singleton` shares its object. A `Resource` has explicit initialization and shutdown. Its resource lifecycle is a useful sequential proxy, with different isolation semantics from child scopes. [Factory](https://python-dependency-injector.ets-labs.org/providers/factory.html), [Singleton](https://python-dependency-injector.ets-labs.org/providers/singleton.html), [Resource](https://python-dependency-injector.ets-labs.org/providers/resource.html).
- Wireup uses `create_sync_container`, `create_async_container` and `enter_scope`. Root lookup supports singletons; transient/scoped resolution requires a scope. Scope exit releases scoped resources. [Lifetimes and scopes](https://maldoinc.github.io/wireup/latest/lifetimes_and_scopes/).
- that-depends supports scoped resources with `container_context` and separate sync/async provider operations. Assign an explicit scope for ContextResource. [Context resources](https://that-depends.modern-python.org/providers/context-resources/).
- modern-di supports by-type and by-provider resolution, cached/uncached factories and explicitly created child containers. [Official documentation](https://modern-di.modern-python.org/).

## Benchmark design

Existing comparative tests time a mix of typed and provider-reference APIs. Retain the distinction in the result labels. For cached resolution, prewarm each cache and assert object identity. For request work, time entry, first resolve and exit together, checking resource cleanup and scope identity. A branched service graph with a shared application dependency, request-scoped unit of work and transient service is a closer model of actual usage than only a linear chain. Keep constructor bodies identical, ensure equivalent cache semantics and avoid actual I/O.

The cold tests before this audit have different timing boundaries: dependency-injector clones a predeclared graph, that-depends builds bare providers, Dishka builds providers and a container with validation disabled, and Wireup compiles registered injectables. Define and disclose exactly what occurs inside the cold operation, including validation and registration. Publish a distinct cold result with these details. The previous Wireup async lifecycle used `asyncio.sleep(0)` in its finalizer, introducing a scheduler yield absent from the other finalizers. Use identical finalizer work for each framework.

Use repeated measurements and warmups, disclose Python build/version, CPU, OS, dependency versions, sample size, summary statistic and command. Keep raw samples or the machine-readable output so the results can be independently summarized. Avoid interpreting single-machine microbenchmarks as application throughput. These practices follow the [pyperf benchmark guidance](https://pyperf.readthedocs.io/en/latest/run_benchmark.html) and [pytest-benchmark usage](https://pytest-benchmark.readthedocs.io/en/latest/usage.html).
