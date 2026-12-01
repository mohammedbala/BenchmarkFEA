"""Private validation sets: problem directories that are NOT part of the repository.

A user may hold material that can be used for checking but may not be redistributed (a vendor's
verification manual under copyright, a client's worked example).  Problems built from such material use the
same format, loader, tolerance policy and quarantine mechanism as the published library
(``verification/problems``, docs/VERIFICATION.md section 3) but live outside of it::

    verification/private/<set>/<problem-id>/{model.json | model.template.json, problem.json}

``verification/private/`` is git-ignored as a whole.  Further directories can be named in the environment
variable ``BENCHFEA_PRIVATE_PROBLEMS`` (several separated by the path separator of the system).

Rules kept by this module and its callers:

* a private set is run only when asked for (``benchfea verify --private``, ``verify_private``); the
  published library (``verify_library()`` with its default root, ``benchfea verify --all``) never includes
  it, with or without the directory;
* its outcomes are reported in a block of their own and are not part of what "verified" means for the
  published library;
* nothing of a private problem (ids, titles, sources, values) is written into a generated document of the
  repository: ``assert_public`` refuses a report that holds one (tools/build_verification_report.py calls it).
"""
from __future__ import annotations

import os
from pathlib import Path

from .problems import find_problems, library_root, verify_library

__all__ = ["ENV_PRIVATE", "PRIVATE_DIRECTORY", "PrivateContentError", "private_roots", "is_private",
           "verify_private", "assert_public", "count_private_problems"]

ENV_PRIVATE = "BENCHFEA_PRIVATE_PROBLEMS"
PRIVATE_DIRECTORY = "private"                      # verification/private, next to verification/problems


class PrivateContentError(Exception):
    """A report meant for a repository document holds a problem of a private validation set."""


def private_roots(start=None) -> list:
    """Existing directories that hold private validation sets, without duplicates: the directories named
    in ``BENCHFEA_PRIVATE_PROBLEMS`` first, then ``verification/private`` of the repository (found like
    ``library_root``).  Empty when there is none."""
    out = []
    for raw in os.environ.get(ENV_PRIVATE, "").split(os.pathsep):
        if raw.strip():
            out.append(Path(raw.strip()).expanduser())
    lib = library_root(start)
    if lib is not None:
        out.append(lib.parent / PRIVATE_DIRECTORY)
    seen, roots = set(), []
    for p in out:
        if p.is_dir():
            key = p.resolve()
            if key not in seen:
                seen.add(key)
                roots.append(p)
    return roots


def is_private(path, start=None) -> bool:
    """``path`` lies in a private validation set: under a directory of ``private_roots``, or under any
    directory ``verification/private`` (also one that belongs to another checkout)."""
    p = Path(path).resolve()
    chain = [p, *p.parents]
    if any(q.name == PRIVATE_DIRECTORY and q.parent.name == "verification" for q in chain):
        return True
    roots = {r.resolve() for r in private_roots(start)}
    return any(q in roots for q in chain)


def verify_private(roots=None, **options) -> list:
    """Run every private validation set: one ``LibraryReport`` per directory of ``roots`` (default:
    ``private_roots()``), with the options of ``verify_library``.  A directory without problems gives a
    report without problems."""
    roots = [Path(r) for r in roots] if roots is not None else private_roots()
    return [verify_library(r, **options) for r in roots]


def assert_public(report) -> None:
    """Raise ``PrivateContentError`` if ``report`` (a ``LibraryReport``) was made from, or holds a problem
    of, a private validation set.  Called before a report is written into a document of the repository."""
    found = [p.directory for p in report.problems if is_private(p.directory)]
    if report.root and is_private(report.root):
        found.insert(0, report.root)
    if found:
        raise PrivateContentError(
            f"{len(found)} item(s) of a private validation set in a report meant for a repository document "
            "(private sets are never written into generated documents; docs/VERIFICATION.md)")


def count_private_problems(roots=None) -> int:
    """Number of problem directories in the private sets (nothing is loaded or run)."""
    roots = [Path(r) for r in roots] if roots is not None else private_roots()
    return sum(len(find_problems(r)) for r in roots)
