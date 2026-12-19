# ruff: noqa: ANN001, ANN201
"""Comparative tier — that-depends (4.4.0).

C1-C3 resolve synchronously via provider.resolve_sync(). C4's async-generator
ContextResource cannot resolve_sync (raises), so C4 awaits resolve() inside a
request context and measures the full async lifecycle.
"""

import asyncio
import typing

from that_depends import BaseContainer, ContextScopes, container_context, providers
from that_depends.providers.context_resources import fetch_context_item_by_type

_BATCH = 100

# Pinned timing shape for C1-C4 and C6; must match every other comparative file (see test_modern_di.py).
_ROUNDS = 200
_ITERATIONS = 1000
_C4_ROUNDS = 100
_C4_ITERATIONS = 3
_C5_ROUNDS = 100
_C5_ITERATIONS = 10


class Dep:
    pass


class Service:
    def __init__(self, dep: Dep) -> None:
        self.dep = dep


class C5:
    pass


class C4:
    def __init__(self, c5: C5) -> None:
        self.c5 = c5


class C3:
    def __init__(self, c4: C4) -> None:
        self.c4 = c4


class C2:
    def __init__(self, c3: C3) -> None:
        self.c3 = c3


class C1:
    def __init__(self, c2: C2) -> None:
        self.c2 = c2


class C0:
    def __init__(self, c1: C1) -> None:
        self.c1 = c1


class Connection:
    def __init__(self) -> None:
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


async def _connection() -> typing.AsyncIterator[Connection]:
    conn = Connection()
    try:
        yield conn
    finally:
        await conn.aclose()


class TransientContainer(BaseContainer):
    dep = providers.Factory(Dep)
    service = providers.Factory(Service, dep=dep.cast)


class SingletonContainer(BaseContainer):
    dep = providers.Singleton(Dep)
    service = providers.Singleton(Service, dep=dep.cast)


class ChainContainer(BaseContainer):
    c5 = providers.Factory(C5)
    c4 = providers.Factory(C4, c5=c5.cast)
    c3 = providers.Factory(C3, c4=c4.cast)
    c2 = providers.Factory(C2, c3=c3.cast)
    c1 = providers.Factory(C1, c2=c2.cast)
    c0 = providers.Factory(C0, c1=c1.cast)


class LifecycleContainer(BaseContainer):
    default_scope = ContextScopes.REQUEST
    connection = providers.ContextResource(_connection)


def test_c1_transient_that_depends(benchmark):
    result = benchmark.pedantic(
        TransientContainer.service.resolve_sync, rounds=_ROUNDS, iterations=_ITERATIONS, warmup_rounds=1
    )
    assert isinstance(result, Service)


def test_c2_singleton_that_depends(benchmark):
    SingletonContainer.service.resolve_sync()  # warm the cache
    result = benchmark.pedantic(
        SingletonContainer.service.resolve_sync, rounds=_ROUNDS, iterations=_ITERATIONS, warmup_rounds=1
    )
    assert isinstance(result, Service)


def test_c3_deep_chain_that_depends(benchmark):
    result = benchmark.pedantic(ChainContainer.c0.resolve_sync, rounds=_ROUNDS, iterations=_ITERATIONS, warmup_rounds=1)
    assert isinstance(result, C0)


def test_c4_request_lifecycle_that_depends(benchmark):
    loop = asyncio.new_event_loop()

    async def _one() -> Connection:
        async with container_context(LifecycleContainer, scope=ContextScopes.REQUEST):
            return await LifecycleContainer.connection.resolve()

    async def _batch() -> list[Connection]:
        return [await _one() for _ in range(_BATCH)]

    def _run_batch() -> list[Connection]:
        return loop.run_until_complete(_batch())

    try:
        result = benchmark.pedantic(_run_batch, rounds=_C4_ROUNDS, iterations=_C4_ITERATIONS, warmup_rounds=1)
    finally:
        loop.close()
    assert len(result) == _BATCH
    assert all(conn.closed for conn in result)


def test_c5_cold_first_resolve_that_depends(benchmark):
    def _cold():
        c5 = providers.Factory(C5)
        c4 = providers.Factory(C4, c5=c5.cast)
        c3 = providers.Factory(C3, c4=c4.cast)
        c2 = providers.Factory(C2, c3=c3.cast)
        c1 = providers.Factory(C1, c2=c2.cast)
        c0 = providers.Factory(C0, c1=c1.cast)
        return c0.resolve_sync()

    result = benchmark.pedantic(_cold, rounds=_C5_ROUNDS, iterations=_C5_ITERATIONS, warmup_rounds=1)
    assert isinstance(result, C0)


# --- C6 context: per-request value pulled by type from the context ------------
class RequestObj:
    pass


class AppDep:
    pass


class Handler:
    def __init__(self, request_obj: RequestObj, app_dep: AppDep) -> None:
        self.request_obj = request_obj
        self.app_dep = app_dep


class ContextContainer(BaseContainer):
    app_dep = providers.Singleton(AppDep)
    request_obj = providers.Factory(fetch_context_item_by_type, RequestObj)  # by-type pull from context
    handler = providers.Factory(Handler, request_obj=request_obj.cast, app_dep=app_dep.cast)


def test_c6_context_that_depends(benchmark):
    def _one_request():
        ro = RequestObj()
        with container_context(global_context={"request": ro}):
            return ContextContainer.handler.resolve_sync()

    result = benchmark.pedantic(_one_request, rounds=_ROUNDS, iterations=_ITERATIONS, warmup_rounds=1)
    assert isinstance(result, Handler)
    assert isinstance(result.request_obj, RequestObj)


def test_c7_checkout_that_depends(benchmark):
    from graph import Checkout, Client, Inventory, Orders, Settings, check_graph, unit_of_work

    def scoped_work(client: Client) -> typing.Iterator:
        yield from unit_of_work(client)

    class CheckoutContainer(BaseContainer):
        default_scope = ContextScopes.REQUEST
        settings = providers.Singleton(Settings)
        client = providers.Singleton(Client, settings=settings.cast)
        work = providers.ContextResource(scoped_work, client=client.cast)
        orders = providers.Factory(Orders, work=work.cast)
        inventory = providers.Factory(Inventory, work=work.cast)
        checkout = providers.Factory(Checkout, orders=orders.cast, inventory=inventory.cast, settings=settings.cast)

    def one():
        with container_context(CheckoutContainer, scope=ContextScopes.REQUEST):
            return CheckoutContainer.checkout.resolve_sync()

    first = one()
    second = benchmark.pedantic(one, rounds=_ROUNDS, iterations=_ITERATIONS, warmup_rounds=1)
    check_graph(first, second)
