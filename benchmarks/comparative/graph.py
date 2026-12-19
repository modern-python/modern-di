from collections.abc import Iterator


class Settings:
    pass


class Client:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings


class UnitOfWork:
    def __init__(self, client: Client) -> None:
        self.client = client
        self.closed = False


def unit_of_work(client: Client) -> Iterator[UnitOfWork]:
    work = UnitOfWork(client)
    try:
        yield work
    finally:
        work.closed = True


class Orders:
    def __init__(self, work: UnitOfWork) -> None:
        self.work = work


class Inventory:
    def __init__(self, work: UnitOfWork) -> None:
        self.work = work


class Checkout:
    def __init__(self, orders: Orders, inventory: Inventory, settings: Settings) -> None:
        self.orders = orders
        self.inventory = inventory
        self.settings = settings


def check_graph(first: Checkout, second: Checkout) -> None:
    for result in (first, second):
        assert result.orders.work is result.inventory.work
        assert result.orders.work.client.settings is result.settings
        assert result.orders.work.closed
    assert first.orders.work is not second.orders.work
    assert first.orders.work.client is second.orders.work.client
