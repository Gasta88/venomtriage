# External Docs: issue-7
Generated: 2026-12-03

> No new external packages (spec §External Dependencies: runtime stays stdlib-only;
> pytest is existing dev/CI, unchanged). The four stdlib modules this slice relies on
> for byte-determinism are summarized below because the spec pins specific behaviors.

## csv (Python 3.11 stdlib)
Source: https://docs.python.org/3.11/library/csv.html

- `csv.writer(csvfile, dialect='excel', **fmtparams)`; open the file with `newline=''`.
- Determinism trap (C-11): `Dialect.lineterminator` defaults to `'\r\n'`. Pass
  `lineterminator="\n"` to emit LF-only tables, else bytes differ across runs/platforms.
- Dialect defaults: `delimiter=','`, `quotechar='"'`, `quoting=QUOTE_MINIMAL`,
  `doublequote=True`, `escapechar=None`, `skipinitialspace=False`.
- `writer.writerow(row)` / `writerows(rows)`; non-strings are `str()`-ified; `None` -> `''`.
- `csv.reader` is hard-coded to treat `'\r'` or `'\n'` as EOL and ignores `lineterminator`.
- Constants `csv.QUOTE_MINIMAL|ALL|NONNUMERIC|NONE`; `csv.Error` on format errors.
- Changed in 3.11: empty `escapechar`/`quotechar` not allowed (irrelevant to defaults).

## json (Python 3.11 stdlib)
Source: https://docs.python.org/3.11/library/json.html

- `json.dumps(obj, *, sort_keys=False, indent=None, ensure_ascii=True, separators=None,
  allow_nan=True, ...)`; `json.dump(obj, fp, ...)` writes to a text file.
- Determinism (D-4): use `sort_keys=True`, `indent=2`; append trailing `"\n"` manually
  (neither `dump` nor `dumps` adds one). With `indent` set, default separators are `(',', ': ')`.
- Output is `str`; no BOM is added. `ensure_ascii=True` (default) escapes non-ASCII.
- dict keys are coerced to `str` — avoid non-str keys (int keys become strings).
- `allow_nan=True` default emits `NaN`/`Infinity` (non-RFC); our data is ints/strings only.
- `json.load`/`loads` raise `JSONDecodeError` (`pos`, `lineno`, `colno`) — useful in tests.

## hashlib (Python 3.11 stdlib)
Source: https://docs.python.org/3.11/library/hashlib.html

- `hashlib.sha256(data=b'')` -> hash object; `.update(bytes)`, `.digest()`, `.hexdigest()`.
- `hexdigest()` returns 64 lowercase hex chars for SHA-256 (the spec's 64-hex values).
- Hash the exact bytes: open fixtures binary (`"rb"`) and feed raw contents (DEC-a).
- `sha256` is in `algorithms_guaranteed`; no OpenSSL-optional algorithm is used.
- Constructors accept keyword-only `usedforsecurity=True` (3.9+; default suits us).
- New in 3.11: `hashlib.file_digest(fileobj, "sha256")` — binary file, state unknown after;
  convenient, but `sha256_file` may simply read + `update` instead.
- `m.update(a); m.update(b)` equals `m.update(a+b)` (chunked hashing is byte-equivalent).

## pkgutil (Python 3.11 stdlib)
Source: https://docs.python.org/3.11/library/pkgutil.html

- `pkgutil.iter_modules(path=None, prefix='')` yields `ModuleInfo(module_finder, name, ispkg)`
  for immediate submodules — pass the package `__path__` (e.g. `venomtriage.adapters.__path__`).
- `ModuleInfo` is a namedtuple (3.6+): read `.name` / `.ispkg`; sort `.name` for determinism.
- `pkgutil.walk_packages(path, prefix, onerror)` recurses (imports packages); not needed for
  a flat adapter package.
- `iter_modules` needs a finder implementing `iter_modules()`; FileFinder/zipimporter do.
- Deprecated since 3.3: `ImpImporter`, `ImpLoader`; `find_loader` is a legacy wrapper —
  avoid these; `iter_modules` is the stable API for D-3 enumeration.
- The D-3 zero-arg probe / `ModuleNotFoundError` classification is application code,
  not a pkgutil API; only the submodule enumeration comes from pkgutil.

---
## Not Fetched
| Package | Reason |
|---------|--------|
| pytest | SKIPPED — existing dev/CI runner, unchanged; already documented in `issue-5-extdocs.md`. |
| argparse, sys, pathlib | SKIPPED — stdlib, stable; not determinism-critical. |
| *(new runtime deps)* | none — spec §External Dependencies: stdlib-only (FR-9). |
