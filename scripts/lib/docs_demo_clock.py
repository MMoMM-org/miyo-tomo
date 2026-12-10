#!/usr/bin/env python3
# version: 0.2.0
"""docs_demo_clock.py — the frozen clock of the docs demo builder (spec 048, SDD ADR-3).

Why this file exists: the demo documents are compared byte for byte, so every
clock Tomo's renderers read has to give one fixed run time, in one time zone,
on any host and any day. The run time and the patches that enforce it are one
concern of their own, kept apart from the builder (`docs_demo.py`) that decides
what is rendered.

This module loads nothing: the caller hands in the module objects whose clocks
are replaced. They must be the very objects the renderers run from, which is
why `docs_demo.frozen_clock()` passes the ones its own loader cache holds.
"""
from __future__ import annotations

import datetime as _datetime
import os
import time
from contextlib import ExitStack, contextmanager
from types import ModuleType
from typing import Iterator

RUN_AT = _datetime.datetime(2026, 3, 9, 9, 30, tzinfo=_datetime.timezone.utc)
RUN_AT_ISO = RUN_AT.strftime("%Y-%m-%dT%H:%M:%SZ")


class _FrozenDatetime(_datetime.datetime):
    """`datetime` whose now() is the run time; everything else is the real class."""

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return RUN_AT.astimezone().replace(tzinfo=None)
        return RUN_AT.astimezone(tz)


class _FrozenTime:
    """The `time` module, except that "now" as a struct is the run time."""

    def __getattr__(self, name: str):
        return getattr(time, name)

    def localtime(self, secs=None):
        return time.localtime(RUN_AT.timestamp() if secs is None else secs)

    def gmtime(self, secs=None):
        return time.gmtime(RUN_AT.timestamp() if secs is None else secs)


@contextmanager
def _env(name: str, value: str | None) -> Iterator[None]:
    """Set (or, for None, unset) one environment variable; put it back on exit."""
    before = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = before


@contextmanager
def patched_attribute(owner: object, name: str, value: object) -> Iterator[None]:
    """Set one attribute of `owner`; put the old value back on exit."""
    before = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, before)


@contextmanager
def frozen_clock(doc_frontmatter: ModuleType, reducer: ModuleType, instruction: ModuleType) -> Iterator[None]:
    """Every clock the renderers read gives RUN_AT, in UTC; all restored on exit.

    Covers `_utc_now` of `doc_frontmatter` (Tomo's `lib.doc_frontmatter`), the
    `time` name of `reducer` (suggestions-reducer), the `datetime` name of
    `instruction` (instruction-render, whose file-name prefix follows the host
    time zone, hence TZ) and the TOMO_VERSION stamp.
    """
    with ExitStack() as stack:
        stack.callback(time.tzset)   # registered first, so it runs after TZ is back
        stack.enter_context(_env("TZ", "UTC"))
        time.tzset()
        stack.enter_context(_env("TOMO_VERSION", None))
        stack.enter_context(patched_attribute(doc_frontmatter, "_utc_now", lambda: RUN_AT_ISO))
        stack.enter_context(patched_attribute(reducer, "time", _FrozenTime()))
        stack.enter_context(patched_attribute(instruction, "datetime", _FrozenDatetime))
        yield
