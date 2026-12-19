<div class="mp-hero" markdown>

<h1 class="mp-lockup">
<img class="mp-logo mp-logo--light" src="assets/lockup-light.svg" alt="modern-di">
<img class="mp-logo mp-logo--dark" src="assets/lockup-dark.svg" alt="" aria-hidden="true">
</h1>

</div>

Type-based dependency injection for Python 3.11+. Declare your providers, and modern-di wires
constructor arguments, manages cached instances and runs their finalizers when their scopes close.

## 1. Install

In a new directory, run:

```bash
uv init
uv add modern-di
```

If you already have a project, run only `uv add modern-di`, or install with
`pip install modern-di` in your Python environment.

## 2. Resolve a dependency

Save as `example.py`:

```python
from dataclasses import dataclass

from modern_di import Container, Group, providers


@dataclass
class Settings:
    app_name: str = "catalog"


@dataclass
class Report:
    settings: Settings


class Dependencies(Group):
    settings = providers.Factory(Settings, cache=True)
    report = providers.Factory(Report)


with Container(groups=[Dependencies]) as container:
    container.validate()
    report = container.resolve(Report)
    assert report.settings is container.resolve(Settings)
    assert report is not container.resolve(Report)
    print(report.settings.app_name)
```

Run it with `uv run python example.py` (or `python example.py`). You should see:

```text
catalog
```

`Report` receives `Settings` through its type annotation. The settings are cached for the root
container's lifetime, while each resolution constructs a new report. `validate()` checks the
dependency graph before resolving it.

A `Group` declares providers, and a `Container` resolves values by type.
Use explicit [factory arguments](providers/factories.md#kwargs) when several providers could
satisfy the same type. See [Resolving dependencies](introduction/resolving.md) for the wiring rules.

## 3. Create once, close at shutdown

Scopes and caching are separate. A factory with `cache=True` creates one instance per container at
its scope; uncached factories create a new instance on every resolve. Add
`CacheSettings(finalizer=...)` to run a cleanup function when the owning container closes.

Resolution is synchronous even in async applications. A creator that needs an `await` belongs in
the application's lifespan. For async finalizers, close the container with `async with`.
See [Lifecycle](providers/lifecycle.md) and [Async resources via lifespan](recipes/async-lifespan.md).

## 4. Add a request scope

Continue the example above in the same file, using a second group with a request-scoped report.
A cached REQUEST provider is shared within one request
and recreated for the next. APP-scoped settings are shared between them.

```python
from modern_di import Scope


class ScopedDependencies(Group):
    settings = providers.Factory(Settings, cache=True)
    report = providers.Factory(Report, scope=Scope.REQUEST, cache=True)


with Container(groups=[ScopedDependencies]) as container:
    container.validate()
    with container.build_child_container(scope=Scope.REQUEST) as first:
        first_report = first.resolve(Report)
        assert first_report is first.resolve(Report)

    with container.build_child_container(scope=Scope.REQUEST) as second:
        second_report = second.resolve(Report)
        assert second_report is not first_report
        assert second_report.settings is first_report.settings
```

See [Scopes](providers/scopes.md) for scope ordering, context and framework-managed child containers.

## 5. Use it in a framework

Framework integrations create a child container for each request or message and close it afterward.
Install the package for your framework and follow its guide.

- Web: [FastAPI](integrations/fastapi.md), [Litestar](integrations/litestar.md), [Starlette](integrations/starlette.md), [aiohttp](integrations/aiohttp.md), [Flask](integrations/flask.md).
- Tasks and events: [FastStream](integrations/faststream.md), [Celery](integrations/celery.md), [taskiq](integrations/taskiq.md), [arq](integrations/arq.md).
- Other: [aiogram](integrations/aiogram.md), [FastMCP](integrations/fastmcp.md), [gRPC](integrations/grpc.md), [Typer](integrations/typer.md).

## 6. Override in tests

The container supports temporary overrides across its whole scope tree. Continue the first example
by replacing its settings for a test.

```python
with Container(groups=[Dependencies]) as container:
    with container.override(Dependencies.settings, Settings(app_name="test")):
        assert container.resolve(Report).settings.app_name == "test"
    assert container.resolve(Report).settings.app_name == "catalog"
```

See [Testing with overrides](recipes/testing-overrides.md) or use the [pytest integration](integrations/pytest.md)
to turn providers into fixtures.

## Where to next

- New to dependency injection? [What dependency injection is](introduction/about-di.md).
- Moving from another framework? [that-depends](migration/from-that-depends.md) or [dependency-injector](migration/from-dependency-injector.md).
- Working with databases? [Async SQLAlchemy](recipes/sqlalchemy.md).
- Stuck on a resolution error? [Provider not registered](troubleshooting/missing-provider.md), [Duplicate provider type](troubleshooting/duplicate-type-error.md), or [Invalid scope dependency](troubleshooting/scope-chain.md).
- Evaluating modern-di? [Comparison](introduction/comparison.md) and [Design decisions](introduction/design-decisions.md).
