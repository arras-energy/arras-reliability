# CLAUDE.md

Guidance for Claude when working in the `arras-energy/arras-reliability`
repository. General package conventions are in the `eudoxys-package` skill
([eudoxys/claude](https://github.com/eudoxys/claude)) and in `arras`'s
`DESIGN.md`; this file records only what is specific to this package.

## What this is

The gridlabd `reliability` module for the `arras` engine, as its own
distribution (`arras-reliability`, top-level package `reliability`,
`arras.modules` entry point `reliability`). Python 3.12 only, alpha. Input:
models that load `module reliability;`; output: the objects' property values
and messages in `arras.runner.Runner` simulations. `arras` installs this
package on demand when a model loads the module (`arras` decision 6.17).

- Docs site: https://arras-energy.github.io/arras-reliability (pdoc from docstrings)
- Maintainer: David P. Chassin
- No CLI; the `arras` command runs models that use the module.

## Where things are

- `MANIFEST.md`: map of every file, a task index, and what not to read.
  Read it first instead of listing folders.
- `DESIGN.md`: numbered decisions. Follow them; ask before departing from
  one.

Depends only on `arras` (`arras-energy/arras`): `arras.model`,
`arras.module`, `arras.oclass`, `arras.runner`, `arras.exceptions`,
`arras.exitcodes`, and the private `arras._core`, `arras._values`, and
`arras._find` (`arras` decisions 1.15, 1.16, 1.18). It imports no other
module package; it calls the functions that other modules' classes
publish (`DESIGN.md` 16.2). The tests need `arras-assert`,
`arras-powerflow`, and `arras-tape`.

## Core conventions

- One module per class (`metrics.py` for class `metrics`), each with one
  public class derived from `_base.ReliabilityClass` whose `NAME` is the
  gridlabd class name; `PROPERTIES` lists the published properties in
  gridlabd's publication order; shared code in `_base.py` and `_common.py`
  (decision 1.7).
- A new class is added to `CLASSES` in `__init__.py` in gridlabd's
  registration order, to `MODULES` and `CLASSES` in
  `_test/test_reliability_module.py`, and to `ORDER` in
  `_validate/extract_classes.py` (its source file).
- Behavior comes from the class event handlers `python:reliability.EVENT`;
  per-object state is kept per model and object name
  (`_common.get_state()`), not in the model.
- Messages reproduce gridlabd's text; a change in a message or result is a
  difference from gridlabd: list it in the module docstring's numbered
  "Differences from gridlabd".
- Errors raise `ReliabilityError` (an `arras.exceptions.ArrasException`);
  a `GL_THROW()` of a class function is `_common.Throw`, written as
  gridlabd's catchall writes it (`DESIGN.md` 16.3).

## Build, test, docs

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install --upgrade pip && pip install -e . pytest pytest-cov
pip install --no-deps "arras-assert @ git+https://github.com/arras-energy/arras-assert" \
  "arras-powerflow @ git+https://github.com/arras-energy/arras-powerflow" \
  "arras-tape @ git+https://github.com/arras-energy/arras-tape"
pytest --cov
python3 src/reliability/_validate/validate_classes.py
python3 .github/check_manifest.py
make docs
```

`pip install -e .` installs `arras` from its `main` unless one is installed;
install an `arras` working copy first (`pip install -e ../arras`) to test
against it. Tests take a few seconds, need no network, and turn `arras`
module installs off (`conftest.py`). CI installs non-editable and also runs
weekly, because `arras` `main` changes without a push here.

## Known rough edges (don't "fix" silently; mention or ask)

- The package imports the private `arras._core` (`DESIGN.md`, Known
  issues).
- `arras-powerflow` does not port faults yet, so `eventgen` cannot fault
  powerflow objects and eight of gridlabd's nine autotests are not ported
  (`DESIGN.md` 16.8). `metrics` and `eventgen` are tested with the
  stand-in module `faults` of `_test/conftest.py`. Don't work around this
  here; the faults belong in `arras-powerflow` (contract: `DESIGN.md`
  16.2; arras-energy/arras-powerflow#7, #8, #9).
- The functions of other modules' objects (`create_fault`,
  `calc_metrics`, ...) are found through their packages' private behavior
  tables (`_common.function()`, `DESIGN.md` 16.2).
- Deltamode is not supported (`DESIGN.md` 16.5).

## Working rules

- Don't commit generated output (`docs/`, `htmlcov/`, `.coverage`).
- `src/reliability/_test/data/` is curated: ported gridlabd autotests, with
  the changes listed in its README.
- When a class, property, message, or result changes: update the module
  docstring and its example output, the package docstring, the README,
  `DESIGN.md`, and, for class definitions, the expected differences in
  `_test/test_validate_classes.py` and `_validate/README.md`.
- Update `MANIFEST.md` when adding, moving, or deleting files.
- A change that needs a change in `arras` goes to `arras` first; this
  repository's CI uses `arras` `main`.
