<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"  srcset="https://raw.githubusercontent.com/modern-python/.github/main/brand/projects/modern-di/lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/modern-python/.github/main/brand/projects/modern-di/lockup-light.svg">
    <img alt="modern-di" src="https://raw.githubusercontent.com/modern-python/.github/main/brand/projects/modern-di/lockup.png" width="420">
  </picture>
</p>

Type-based dependency injection for Python 3.11+. Declare your providers, and modern-di wires
constructor arguments, manages cached instances and runs their finalizers when their scopes close.

## Quickstart

In a new directory, run:

```bash
uv init
uv add modern-di
```

If you already have a project, run only `uv add modern-di`, or install with
`pip install modern-di` in your Python environment.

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

## Learn more

- [Quickstart](https://modern-di.modern-python.org/): request scopes, lifecycle and testing.
- [FastAPI](https://modern-di.modern-python.org/integrations/fastapi/), [Litestar](https://modern-di.modern-python.org/integrations/litestar/) and [FastStream](https://modern-di.modern-python.org/integrations/faststream/): framework integrations.
- [Design decisions](https://modern-di.modern-python.org/introduction/design-decisions/): synchronous resolution, async finalizers and the design trade-offs.
- [Migration from that-depends](https://modern-di.modern-python.org/migration/from-that-depends/) and [dependency-injector](https://modern-di.modern-python.org/migration/from-dependency-injector/).

Usage examples: [FastAPI template](https://github.com/modern-python/fastapi-sqlalchemy-template) and [Litestar template](https://github.com/modern-python/litestar-sqlalchemy-template).

## Packages

Each integration is installed separately.

[![GitHub stars](https://img.shields.io/github/stars/modern-python/modern-di)](https://github.com/modern-python/modern-di/stargazers)
[![Context7](https://img.shields.io/badge/Context7-docs-blue)](https://context7.com/modern-python/modern-di)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)

| Project                                                                       | Badges                                                                                                                                                                                                                                                                 |
|-------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| modern-di                                                                     | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di.svg)](https://pypi.python.org/pypi/modern-di) [![downloads](https://static.pepy.tech/badge/modern-di/month)](https://pepy.tech/projects/modern-di)                                             |
| [modern-di-aiogram](https://github.com/modern-python/modern-di-aiogram)       | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-aiogram.svg)](https://pypi.python.org/pypi/modern-di-aiogram) [![downloads](https://static.pepy.tech/badge/modern-di-aiogram/month)](https://pepy.tech/projects/modern-di-aiogram)             |
| [modern-di-aiohttp](https://github.com/modern-python/modern-di-aiohttp)       | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-aiohttp.svg)](https://pypi.python.org/pypi/modern-di-aiohttp) [![downloads](https://static.pepy.tech/badge/modern-di-aiohttp/month)](https://pepy.tech/projects/modern-di-aiohttp)             |
| [modern-di-arq](https://github.com/modern-python/modern-di-arq)               | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-arq.svg)](https://pypi.python.org/pypi/modern-di-arq) [![downloads](https://static.pepy.tech/badge/modern-di-arq/month)](https://pepy.tech/projects/modern-di-arq)                             |
| [modern-di-celery](https://github.com/modern-python/modern-di-celery)         | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-celery.svg)](https://pypi.python.org/pypi/modern-di-celery) [![downloads](https://static.pepy.tech/badge/modern-di-celery/month)](https://pepy.tech/projects/modern-di-celery)                 |
| [modern-di-fastapi](https://github.com/modern-python/modern-di-fastapi)       | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-fastapi.svg)](https://pypi.python.org/pypi/modern-di-fastapi) [![downloads](https://static.pepy.tech/badge/modern-di-fastapi/month)](https://pepy.tech/projects/modern-di-fastapi)             |
| [modern-di-fastmcp](https://github.com/modern-python/modern-di-fastmcp)       | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-fastmcp.svg)](https://pypi.python.org/pypi/modern-di-fastmcp) [![downloads](https://static.pepy.tech/badge/modern-di-fastmcp/month)](https://pepy.tech/projects/modern-di-fastmcp)             |
| [modern-di-faststream](https://github.com/modern-python/modern-di-faststream) | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-faststream.svg)](https://pypi.python.org/pypi/modern-di-faststream) [![downloads](https://static.pepy.tech/badge/modern-di-faststream/month)](https://pepy.tech/projects/modern-di-faststream) |
| [modern-di-flask](https://github.com/modern-python/modern-di-flask)           | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-flask.svg)](https://pypi.python.org/pypi/modern-di-flask) [![downloads](https://static.pepy.tech/badge/modern-di-flask/month)](https://pepy.tech/projects/modern-di-flask)                     |
| [modern-di-grpc](https://github.com/modern-python/modern-di-grpc)             | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-grpc.svg)](https://pypi.python.org/pypi/modern-di-grpc) [![downloads](https://static.pepy.tech/badge/modern-di-grpc/month)](https://pepy.tech/projects/modern-di-grpc)                         |
| [modern-di-litestar](https://github.com/modern-python/modern-di-litestar)     | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-litestar.svg)](https://pypi.python.org/pypi/modern-di-litestar) [![downloads](https://static.pepy.tech/badge/modern-di-litestar/month)](https://pepy.tech/projects/modern-di-litestar)         |
| [modern-di-pytest](https://github.com/modern-python/modern-di-pytest)         | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-pytest.svg)](https://pypi.python.org/pypi/modern-di-pytest) [![downloads](https://static.pepy.tech/badge/modern-di-pytest/month)](https://pepy.tech/projects/modern-di-pytest)                 |
| [modern-di-starlette](https://github.com/modern-python/modern-di-starlette)   | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-starlette.svg)](https://pypi.python.org/pypi/modern-di-starlette) [![downloads](https://static.pepy.tech/badge/modern-di-starlette/month)](https://pepy.tech/projects/modern-di-starlette)     |
| [modern-di-taskiq](https://github.com/modern-python/modern-di-taskiq)         | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-taskiq.svg)](https://pypi.python.org/pypi/modern-di-taskiq) [![downloads](https://static.pepy.tech/badge/modern-di-taskiq/month)](https://pepy.tech/projects/modern-di-taskiq)                 |
| [modern-di-typer](https://github.com/modern-python/modern-di-typer)           | [![Supported versions](https://img.shields.io/pypi/pyversions/modern-di-typer.svg)](https://pypi.python.org/pypi/modern-di-typer) [![downloads](https://static.pepy.tech/badge/modern-di-typer/month)](https://pepy.tech/projects/modern-di-typer)                     |

<p align="center">
  <img src="docs/assets/modern-di-sticker.png" alt="modern-di sticker" width="240">
</p>

## Links

- [Documentation](https://modern-di.modern-python.org)
- [PyPI](https://pypi.org/project/modern-di)
- [License](https://github.com/modern-python/modern-di/blob/main/LICENSE)

If this project saves you time, consider giving it a star on GitHub.

## Part of `modern-python`

Browse the full list of templates and libraries in
[`modern-python`](https://github.com/modern-python). See the org profile for the categorized index.
