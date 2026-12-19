"""Runs the ```python blocks in README.md and docs/ as tests (`just test-docs`).

Blocks on one page share a namespace, in page order. A block that is not meant to run carries
`<!-- skip: next "reason" -->` above its fence; hidden setup goes in `<!-- invisible-code-block: python -->`.
A block that demonstrates an error carries `<!-- raises: ErrorClassName -->` and passes only if it raises that.
"""

import ast
import asyncio
import importlib.machinery
import importlib.util
import inspect
import pathlib
import re
import sys
import types
from collections.abc import Iterator

import pytest
from sybil import Document, Example, Region, Sybil
from sybil.parsers.markdown import ClearNamespaceParser, CodeBlockParser, SkipParser
from sybil.parsers.markdown.lexers import DirectiveInHTMLCommentLexer


_UNINSTALLED_PACKAGES = frozenset(
    {
        "aiohttp",
        "fastapi",
        "faststream",
        "litestar",
        "modern_di_fastapi",
        "modern_di_litestar",
        "modern_di_pytest",
        "pydantic_ai",
        "redis",
        "sqlalchemy",
        "uvicorn",
    }
)

_EXCLUDED_PAGES = (
    "docs/adr/*",
    "docs/agents/*",
    "docs/migration/to-*.md",
    "docs/migration/from-dependency-injector.md",
)

_FRAMEWORK_INDEPENDENT_INTEGRATION_PAGES = frozenset({"writing-integrations.md"})

_EXPECTED_ERROR_KEY = "__docs_expected_error__"

_PAGE_MODULE_KEY = "__docs_page_module__"

_RUN_OPTIONS = {"docs_integrations": False}

_RAISES_LEXER = DirectiveInHTMLCommentLexer("raises", arguments=r"\w+")


def _expect_error(example: Example) -> None:
    example.namespace[_EXPECTED_ERROR_KEY] = example.parsed


def _parse_raises(document: Document) -> Iterator[Region]:
    for lexed in _RAISES_LEXER(document):
        yield Region(lexed.start, lexed.end, lexed.lexemes["arguments"], _expect_error)


def _page_module(example: Example) -> types.ModuleType:
    module = example.namespace.get(_PAGE_MODULE_KEY)
    if module is None:
        page = pathlib.Path(example.path)
        name = re.sub(r"\W", "_", f"docs_example_{page.parent.name}_{page.stem}")
        spec = importlib.machinery.ModuleSpec(
            name, importlib.machinery.SourceFileLoader(name, str(page)), origin=str(page)
        )
        spec.has_location = True
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        example.namespace[_PAGE_MODULE_KEY] = module
    return module


def _run(example: Example) -> None:
    source = "\n" * (example.line + example.parsed.line_offset) + example.parsed
    code = compile(source, example.path, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT, dont_inherit=True)
    result = eval(code, vars(_page_module(example)))  # noqa: S307
    if inspect.iscoroutine(result):
        asyncio.run(result)


def _evaluate_python(example: Example) -> None:
    expected_error = example.namespace.pop(_EXPECTED_ERROR_KEY, None)
    try:
        _run(example)
    except ModuleNotFoundError as error:
        if _RUN_OPTIONS["docs_integrations"] or (error.name or "").partition(".")[0] not in _UNINSTALLED_PACKAGES:
            raise
        pytest.skip(f"{error.name} is not installed in this repo")
    except Exception as error:
        if type(error).__name__ != expected_error:
            raise
        return
    if expected_error:
        pytest.fail(f"expected the block to raise {expected_error}, it raised nothing")


_collect_docs = Sybil(
    parsers=[
        CodeBlockParser("python", _evaluate_python),
        SkipParser(),
        ClearNamespaceParser(),
        _parse_raises,
    ],
    path=".",
    patterns=["*.md"],
    excludes=_EXCLUDED_PAGES,
).pytest()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--docs-integrations",
        action="store_true",
        help="also run the framework pages under docs/integrations/, and fail instead of skip on a missing package",
    )


def pytest_configure(config: pytest.Config) -> None:
    _RUN_OPTIONS["docs_integrations"] = config.getoption("--docs-integrations")


def pytest_collect_file(file_path: pathlib.Path, parent: pytest.Collector) -> pytest.Collector | None:
    root = pathlib.Path(__file__).parent
    if file_path != root / "README.md" and not file_path.is_relative_to(root / "docs"):
        return None
    if (
        file_path.parent.name == "integrations"
        and file_path.name not in _FRAMEWORK_INDEPENDENT_INTEGRATION_PAGES
        and not parent.config.getoption("--docs-integrations")
    ):
        return None
    return _collect_docs(file_path, parent)
