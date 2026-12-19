# Migration from `that-depends`

Start by migrating one dependency graph and its tests. The main changes are how providers are registered, where instances live, and where asynchronous work happens.

This guide covers that-depends 4.4.0 and modern-di 4.x. Both require Python 3.11 or newer. The examples run in CI against that-depends 4.4.0 and the modern-di checkout.

## Before you start { #1-install }

Install modern-di alongside your existing package while you migrate.

```bash
uv add 'modern-di>=4,<5'
```

Search your application for `BaseContainer`, `@inject`, `Provide`, `resolve_sync`, `container_context`, override calls and startup or shutdown hooks. In particular, identify resources that require an asynchronous creator.

If you use a framework integration, install its separate package. FastStream users on 0.6 also need to upgrade to 0.7 because [modern-di-faststream](https://github.com/modern-python/modern-di-faststream/blob/main/pyproject.toml) requires FastStream 0.7.

## Migrate one dependency graph { #4-migrate-the-dependency-graph }

The following example uses a service with app-wide settings and a request-scoped session. The session is a stand-in for a database session, with a close flag so you can test its lifecycle without a database.

Run this shared code first, then either version below in the same Python session.

```python
from dataclasses import dataclass


@dataclass
class Settings:
    name: str = "catalog"


@dataclass
class Session:
    closed: bool = False

    def close(self) -> None:
        self.closed = True


@dataclass
class Service:
    settings: Settings
    session: Session

    def name(self) -> str:
        return self.settings.name
```

### Before: that-depends

```python
from collections.abc import Iterator
from that_depends import BaseContainer, ContextScopes, container_context, providers


def create_session() -> Iterator[Session]:
    session = Session()
    try:
        yield session
    finally:
        session.close()


class LegacyDependencies(BaseContainer):
    default_scope = ContextScopes.REQUEST
    settings = providers.Singleton(Settings)
    session = providers.ContextResource(create_session)
    service = providers.Factory(Service, settings=settings.cast, session=session.cast)


with container_context(LegacyDependencies, scope=ContextScopes.REQUEST):
    first = LegacyDependencies.service.resolve_sync()
    second = LegacyDependencies.service.resolve_sync()
    assert first.name() == "catalog"
    assert first is not second
    assert first.settings is second.settings
    assert first.session is second.session

assert first.session.closed

with container_context(LegacyDependencies, scope=ContextScopes.REQUEST):
    other = LegacyDependencies.service.resolve_sync()
    assert other.settings is first.settings
    assert other.session is not first.session

LegacyDependencies.tear_down_sync()
```

### After: modern-di

```python
from modern_di import Container, Group, Scope, providers


class Dependencies(Group, scope=Scope.REQUEST):
    settings = providers.Factory(Settings, scope=Scope.APP, cache=True)
    session = providers.Factory(
        Session, cache=providers.CacheSettings(finalizer=Session.close),
    )
    service = providers.Factory(Service)


with Container(groups=[Dependencies]) as container:
    container.validate()

    with container.build_child_container(scope=Scope.REQUEST) as request:
        first = request.resolve(Service)
        second = request.resolve_provider(Dependencies.service)
        assert first.name() == "catalog"
        assert first is not second
        assert first.settings is second.settings
        assert first.session is second.session

    assert first.session.closed

    with container.build_child_container(scope=Scope.REQUEST) as request:
        other = request.resolve(Service)
        assert other.settings is first.settings
        assert other.session is not first.session
```

Both versions pass the same assertions. Every service resolution creates a new service, settings are shared for the app, and sessions are shared only within a request and closed at its end.

<!-- invisible-code-block: python
import pytest

with Container(groups=[Dependencies]) as container:
    with pytest.raises(RuntimeError, match="request failed"):
        with container.build_child_container(scope=Scope.REQUEST) as request:
            failed_session = request.resolve(Session)
            raise RuntimeError("request failed")
    assert failed_session.closed
-->

## How resolution and scopes change { #2-key-conceptual-shifts }

- A `Group` declares providers. Create a separate `Container(groups=[...])` at application startup. Replace direct calls on the old container class with `container.resolve(Type)` or `container.resolve_provider(Group.provider)`.
- Use type annotations to wire creator parameters. To choose a particular provider explicitly, pass it in `kwargs={"parameter": Group.provider}`. Drop `.cast`.
- Resolution is synchronous, even when a resolved service has async methods. Place actual asynchronous creation and I/O in application code or a lifespan.

### Preserve instance lifetimes { #5-context-resources-and-request-scope }

A modern-di scope determines which container owns a provider. Caching is a separate choice. `Scope.APP, cache=True` replaces a singleton and `Scope.REQUEST, cache=True` gives one instance per request.

A group default affects all its providers, so copying `default_scope = ContextScopes.REQUEST` directly to a modern-di group can change an app-wide singleton into a request-cached factory. Set explicit scopes first. The example uses a REQUEST default, with an explicit APP scope for settings.

`Scope.APP → SESSION → REQUEST → ACTION → STEP` is an ordered hierarchy. A provider can depend on providers at its own or a broader scope. The framework integration usually builds the request child for you. `ContextScopes.ANY` and `INJECT` require choosing the actual scope and creating or closing a child around the work. See [Scopes](../providers/scopes.md).

### Multiple providers returning the same type

In a name-based container you might have two providers returning the same type. Modern-di registers providers by their bound type. Use a reference-only provider when you need two instances of the same type.

```python
from dataclasses import dataclass
from modern_di import Container, Group, providers


@dataclass
class Database:
    role: str


@dataclass
class Repository:
    primary: Database
    replica: Database


class Databases(Group):
    primary = providers.Factory(Database, kwargs={"role": "primary"}, cache=True)
    replica = providers.Factory(
        Database, kwargs={"role": "replica"}, cache=True, bound_type=None,
    )
    repository = providers.Factory(Repository, kwargs={"replica": replica})


with Container(groups=[Databases]) as container:
    container.validate()
    repo = container.resolve(Repository)
    assert repo.primary is container.resolve(Database)
    assert repo.replica is container.resolve_provider(Databases.replica)
    assert repo.primary is not repo.replica
```

The primary database is resolved by type. The replica is selected explicitly through its provider reference. Use [aliases](../providers/alias.md) when one provider should be registered under several types.

## Migrate async resources { #6-async-resources }

Keep the creation and cleanup frequency of each resource.

| Existing provider | Migration |
| --- | --- |
| `Resource` or `ContextResource` with a synchronous creator | Cached factory at the appropriate scope, with a finalizer. |
| `Resource` or `AsyncSingleton` requiring `await` | Build it in the application lifespan and expose the instance through a context provider. |
| Request resource requiring `await` | Acquire it before resolving request dependencies and release it after their container closes. |
| `AsyncFactory` | Inject its synchronous dependencies and explicitly await a fresh result at each call site. |

A SQLAlchemy async engine or session can be created synchronously even though its finalizer may be async. Use `CacheSettings(finalizer=...)` and close its container with `async with` or `await close_async()`.

!!! warning "Async creators"
    Passing an `async def` creator to a regular `Factory` produces a coroutine object. The container does not await it.

### Preserve per-call async behavior

An uncached `AsyncFactory` creates a new result each time. Moving the result into the app's lifespan would share it across calls.

```python
import asyncio
from dataclasses import dataclass
from that_depends import BaseContainer, providers


@dataclass
class Ticket:
    pass


async def issue_ticket() -> Ticket:
    return Ticket()


class LegacyTickets(BaseContainer):
    ticket = providers.AsyncFactory(issue_ticket)


async def issue_twice() -> None:
    first = await LegacyTickets.ticket.resolve()
    second = await LegacyTickets.ticket.resolve()
    assert first is not second


asyncio.run(issue_twice())
```

In modern-di, make the operation a method on a synchronously constructed object. Resolve that object once and await its method as often as needed.

```python
import asyncio
from modern_di import Container, Group, providers


class TicketIssuer:
    async def issue(self) -> Ticket:
        return Ticket()


class Tickets(Group):
    issuer = providers.Factory(TicketIssuer, cache=True)


async def issue_twice() -> None:
    async with Container(groups=[Tickets]) as container:
        issuer = container.resolve(TicketIssuer)
        first = await issuer.issue()
        second = await issuer.issue()
        assert first is not second


asyncio.run(issue_twice())
```

### Own async resources outside the container

Use a `ContextProvider` to supply a resource that must be acquired asynchronously. Close dependent objects before releasing the resource. In this example the context manager represents acquiring and releasing a connection.

```python
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from modern_di import Container, Group, Scope, providers


class Connection:
    closed = False


@asynccontextmanager
async def connect() -> AsyncIterator[Connection]:
    connection = Connection()
    try:
        yield connection
    finally:
        connection.closed = True


class Connections(Group):
    connection = providers.ContextProvider(Connection, scope=Scope.REQUEST)


async def handle_request() -> None:
    async with Container(groups=[Connections]) as container:
        async with connect() as connection:
            async with container.build_child_container(
                scope=Scope.REQUEST, context={Connection: connection},
            ) as request:
                assert request.resolve(Connection) is connection
                assert not connection.closed
            assert not connection.closed
        assert connection.closed


asyncio.run(handle_request())
```

Use the same pattern with an APP-scoped context provider for an asynchronous singleton. For FastAPI lifespan ordering, follow [Async resources via lifespan](../recipes/async-lifespan.md). If a finalizer depends on an external resource, enter the resource before the container so the container closes first. With `setup_di(..., manage_lifespan=False)`, you can own that ordering explicitly.

<!-- invisible-code-block: python
import pytest
from modern_di.exceptions import ContextValueNotSetError

with Container(groups=[Connections]) as container:
    with container.build_child_container(scope=Scope.REQUEST) as request:
        with pytest.raises(ContextValueNotSetError):
            request.resolve(Connection)
-->

A context provider also replaces `State` or `fetch_context_item`. Supply the value to the container at the provider's scope. Context values do not automatically propagate between containers. See [Context providers](../providers/context.md) for missing values, defaults and typed context.

## Migrate the framework integration { #8-framework-integration-and-routes }

Install the package for your framework, such as `modern-di-fastapi`, `modern-di-litestar` or `modern-di-faststream`.

### Before: FastAPI

```python
import fastapi
from fastapi.testclient import TestClient
from that_depends import BaseContainer, providers


class LegacyWebDependencies(BaseContainer):
    settings = providers.Singleton(Settings)


old_app = fastapi.FastAPI()


@old_app.get("/name")
async def get_name(settings: Settings = fastapi.Depends(LegacyWebDependencies.settings)):
    return {"name": settings.name}


with TestClient(old_app) as client:
    assert client.get("/name").json() == {"name": "catalog"}

LegacyWebDependencies.tear_down_sync()
```

### After: FastAPI

```python
import fastapi
from fastapi.testclient import TestClient
from modern_di import Container, Group, providers
from modern_di_fastapi import FromDI, setup_di


class WebDependencies(Group):
    settings = providers.Factory(Settings, cache=True)


app = fastapi.FastAPI()
container = Container(groups=[WebDependencies])
setup_di(app, container)
container.validate()


@app.get("/name")
async def get_name(settings: Settings = FromDI(Settings)):
    return {"name": settings.name}


with TestClient(app) as client:
    assert client.get("/name").json() == {"name": "catalog"}

assert container.closed
```

Remove the old `DIContextMiddleware` and custom router class if your application used them. The integration creates request containers and closes the root container at shutdown. Call `validate()` after the setup call so its framework context providers are registered.

Follow the current integration documentation for [FastAPI](../integrations/fastapi.md), [Litestar](../integrations/litestar.md), [FastStream](../integrations/faststream.md), and [pytest](../integrations/pytest.md). Other framework packages are listed on the [home page](../index.md#5-use-it-in-a-framework).

## Check lifecycle and tests { #7-lifecycle-and-testing }

Run your existing tests before removing that-depends. Verify:

- The application starts and `container.validate()` succeeds after framework registration.
- Cached APP providers are shared across requests. REQUEST providers are isolated and their finalizers run even when a handler raises.
- Each async factory invocation still performs the intended work and context providers are populated before use.
- Test overrides restore the original value, including after an exception.

Overrides use the provider reference and are shared across the container tree.

```python
from modern_di import Container, Group, providers


class TestDependencies(Group):
    settings = providers.Factory(Settings, cache=True)


with Container(groups=[TestDependencies]) as container:
    original = container.resolve(Settings)
    replacement = Settings(name="test")
    try:
        with container.override(TestDependencies.settings, replacement):
            assert container.resolve(Settings) is replacement
            raise RuntimeError("test failed")
    except RuntimeError:
        pass
    assert container.resolve(Settings) is original
```

Providers are initialized lazily. Replace any necessary `init_resources()` startup check with explicit resolves of those providers. Replace `tear_down()` with `close_async()` or `close_sync()`, or use the container as a context manager. See [Lifecycle](../providers/lifecycle.md) and [Testing with overrides](../recipes/testing-overrides.md).

Once your application and tests pass, remove the old dependency and its extras.

## Provider reference { #3-provider-mapping }

Use this table when you encounter a provider or API specific to your existing application.

| `that-depends` | `modern-di` replacement | Where to look |
|---|---|---|
| `BaseContainer` | `Group` (schema) + `Container(groups=[...])` (runtime) | [Dependency graph](#4-migrate-the-dependency-graph) |
| `BaseContainer.connect_containers(A, B)` | One `Container(groups=[A, B])`; close children, then the root | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Factory` | `providers.Factory(...)` | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Singleton` | `providers.Factory(..., scope=Scope.APP, cache=True)` | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Resource` (sync gen / ctx mgr) | `providers.Factory(..., cache=CacheSettings(finalizer=...))` | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Resource` (async gen / ctx mgr) | Resource-owning lifespan + `ContextProvider` (or sync creator + async finalizer) | [Async resources](#6-async-resources) |
| `ContextResource` | Cached factory at its chosen scope, or context provider for async acquisition | [Async resources](#6-async-resources) |
| `AsyncFactory` | Inject dependencies and explicitly await a new result at the call site | [Async resources](#6-async-resources) |
| `AsyncSingleton` | APP lifespan + `ContextProvider` | [Async resources](#6-async-resources) |
| `Object` | `providers.Factory` with a creator that returns the value | [Dependency graph](#4-migrate-the-dependency-graph) |
| `List` | `providers.Factory` with a creator that returns a list | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Dict` | `providers.Factory` with a creator that returns a dict | [Dependency graph](#4-migrate-the-dependency-graph) |
| `Selector` | No direct equivalent | [Alternatives](#9-no-direct-equivalent) |
| `AttrGetter` (`provider.attr`) | `provider.derive(lambda value: value.attr)` | [Derived values](../providers/factories.md#derived-values) |
| `ThreadLocalSingleton` | No direct equivalent | [Alternatives](#9-no-direct-equivalent) |
| `State` | `ContextProvider` + `set_context` | [Scopes](#5-context-resources-and-request-scope) |
| `provider.bind(T)` | `providers.Factory(..., bound_type=T)`; add an `Alias` per extra type | [Dependency graph](#4-migrate-the-dependency-graph) |
| `ContextScopes` / `default_scope` | Choose explicit `Scope` values before setting a group default | [Scopes](#5-context-resources-and-request-scope) |
| `@inject` + `Provide[Container.x]`, `Provide()` or `Provide["Container.x"]` (web) | `FromDI(T)` from the framework integration | [Framework integration](#8-framework-integration-and-routes) |
| `fastapi.Depends(Container.x)` / `litestar.di.Provide(Container.x)` | `FromDI(T)` from the framework integration | [Framework integration](#8-framework-integration-and-routes) |
| `@inject` + `Provide[...]` (non-web) | Explicit `container.resolve(T)` | [Alternatives](#9-no-direct-equivalent) |
| `experimental.LazyProvider` | Not needed: type-based wiring never imports the provider | [Dependency graph](#4-migrate-the-dependency-graph) |
| `BaseContainer.resolve(func)` / `resolver(func)` | Register `func` as a `Factory` and resolve that | [Alternatives](#9-no-direct-equivalent) |
| `container_context()` | `container.build_child_container(scope=..., context=...)` | [Scopes](#5-context-resources-and-request-scope) |
| `DIContextMiddleware` | The integration's setup call, such as `setup_di(app, container)` or `ModernDIPlugin(container)` | [Framework integration](#8-framework-integration-and-routes) |
| `fetch_context_item` / `_by_type` | `ContextProvider(T)` | [Scopes](#5-context-resources-and-request-scope) |
| `init_resources()` | Resolve selected providers at startup when eager creation matters | [Lifecycle and testing](#7-lifecycle-and-testing) |
| `tear_down()` / `tear_down_sync()` | `await container.close_async()` / `container.close_sync()` | [Lifecycle and testing](#7-lifecycle-and-testing) |
| `with Container.override_providers_sync({...}):` | One `with container.override(provider, mock):` per provider | [Lifecycle and testing](#7-lifecycle-and-testing) |
| `provider.override_sync(mock)` | `container.override(provider, mock)` | [Lifecycle and testing](#7-lifecycle-and-testing) |
| `with provider.override_context_sync(mock):` | `with container.override(provider, mock):` | [Lifecycle and testing](#7-lifecycle-and-testing) |

## Alternatives for other APIs { #9-no-direct-equivalent }

- `Selector`: use a typed creator to choose an implementation, or an alias if the choice is fixed at startup.
- `ThreadLocalSingleton`: use an uncached factory backed by `threading.local()` if thread-local identity is still required.
- `Object`, `List` and `Dict`: use typed creators that return the value or collection. Pass literals directly in `kwargs` when they only serve one consumer. Collection return types register under their bare origin, so use `bound_type=None` and a provider reference for additional collections of the same type.
- `provider.bind(A, B)`: use a factory bound to one type and an alias for each additional type.
- `@inject`, `Provide`, `BaseContainer.resolve(func)` and `resolver(func)` outside framework handlers: resolve dependencies explicitly at the composition boundary, or register a callable as a reference-only factory and resolve it through `resolve_provider()`. For generators and context managers, pass the dependency explicitly and keep its owning container open until iteration or context exit.

See [Factories](../providers/factories.md), [Resolving dependencies](../introduction/resolving.md), and [Aliases](../providers/alias.md) for details.
