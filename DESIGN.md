# arras-energy/arras-reliability — package design (draft 1)

Status: package decisions (group 1) from `arras-energy/arras-module-template`,
2026-11-28; module decisions (group N) to be written.

TEMPLATE: group 1 records the decisions that every module distribution
shares; keep them and edit only what differs for this module. Add the
module's own decisions as a new group. If the module moved from `arras`,
the group keeps the number it had in `arras/DESIGN.md` (as group 8 in
`arras-assert` and group 10 in `arras-tape`), so citations name the same
decision in both repositories.

## Purpose

`arras-reliability` is the gridlabd `reliability` module for the `arras` engine of
Arras Energy (HiPAS GridLAB-D), as a distribution of its own. It provides
the top-level package `reliability`, which registers the module's classes and
`reliability::` globals when a model loads the module (`module reliability;`),
and gives their objects the behavior of gridlabd's `module/reliability` in
`arras.runner.Runner` simulations.

Excluded: the `arras` engine itself (models, classes, the runner, the
find-expression subset `arras._find`, and the core behavior of
`arras._core`), which is in
[arras-energy/arras](https://github.com/arras-energy/arras).

Reference version: gridlabd `master` at 076e78a (2026-08-16). Every
"Differences from gridlabd" section in the module docstrings is stated
against that commit.

## Decisions settled

Decisions are numbered `MAJOR.MINOR`, as in `arras`. Numbers are
permanent: a new decision takes the next minor number in its group, and a
reversed decision is edited in place with the date noted rather than
deleted.

### 1. Package

| # | Decision |
|---|---|
| 1.1 | The distribution `arras-reliability`, in the repository `arras-energy/arras-reliability`, holds the top-level package `reliability` in `src/reliability/` and registers it as the `arras.modules` entry point `reliability = "reliability:load"` (`arras` decisions 1.13, 1.14). It depends on `arras` only (`arras @ git+https://github.com/arras-energy/arras`, in `requirements.txt`) and otherwise on the standard library. |
| 1.2 | `arras` installs the distribution when a model loads `reliability` and no installed package provides it (`arras.model.install_module()`, `arras` decision 6.17); users may install it ahead of time with `pip`. Nothing in this package installs other packages. |
| 1.3 | Tests are fast and self-contained: no network, no credentials, no gridlabd install. The repository `conftest.py` turns `arras` module installs off. Coverage is reported but has no threshold. The README examples and the module docstring examples run as doctests. The ported autotests load `module assert;`, so `arras-assert` is a test dependency, installed by CI with `--no-deps` and not listed in `requirements.txt`. |
| 1.4 | Python 3.12 only (`requires-python = "== 3.12.*"`), as `arras`. CI pins `ubuntu-24.04` and Python 3.12, installs the package non-editable (with `arras` from its `main`), checks `MANIFEST.md`, runs pylint (informational) and the tests with coverage, and runs weekly as well, because `arras` changes without a push here. |
| 1.5 | Documentation is pdoc from the docstrings, published with the coverage report at https://arras-energy.github.io/arras-reliability after Validation passes on `main`. The docstring style is `arras`'s (decision 1.7 there): Syntax, a spec-style Description, Examples with real output, Caveats, Differences from gridlabd, References. |
| 1.6 | Validation compares the classes the package registers with the classes gridlabd's C++ source publishes, extracted by a script (`src/reliability/_validate/extract_classes.py`) into `src/reliability/_validate/data/gridlabd_classes.json`, since there is no gridlabd build to run `--modhelp`; the differences found are recorded in `src/reliability/_validate/README.md` and checked by a test, so a change in the class definitions shows up as a test failure. Behavior is validated by the ported gridlabd autotests (`src/reliability/_test/data/`). |
| 1.7 | One module per class, with one public class whose `NAME` is the gridlabd class name, derived from `_base.ReliabilityClass`, which registers the class from its `NAME`, `PASSCONFIG`, `TRL`, `PROPERTIES`, and `EVENTS`. Object behavior comes from class event handlers `python:reliability.EVENT` (`arras` decision 2.6), which dispatch to the classmethod `EVENT(model, name, t)` of the object's class. Shared code is in private modules: `_base.py` (registration), `_common.py` (messages, per-object state, and the names imported from `arras._core`). |
| 1.8 | Errors raise `ReliabilityError` (an `arras.exceptions.ArrasException`); object errors are written as `gl_error()` writes them and end the run with `RUNERR` (`Runner.setexitcode()`, `arras` decision 2.14), as gridlabd's `output_error()` does. |

## Conventions inherited

From `arras` ([DESIGN.md](https://github.com/arras-energy/arras/blob/main/DESIGN.md),
"Conventions inherited"), and through it the Eudoxys package guidelines
([eudoxys/claude](https://github.com/eudoxys/claude), `skills/eudoxys-package`):

- `src/` layout with the tests in `src/reliability/_test/` and their data in
  `src/reliability/_test/data/`, each with a README (`arras` decision 1.11);
  test file names start with `test_reliability_` so that they do not repeat
  those of other packages;
- one module per class with one public class; private helpers start
  with `_`;
- behavior from class event handlers `python:reliability.EVENT` (`arras`
  decisions 1.13, 2.6); messages through `Runner.current()`;
- exceptions derived from `arras.exceptions.ArrasException`
  (`ReliabilityError`), arguments checked early;
- "Differences from gridlabd" numbered in each module docstring with the
  reference commit (`arras` decision 1.4);
- pinned runner and Python in CI; pylint informational; coverage
  informational;
- one concern per PR, each PR referencing an approved issue
  (`CONTRIBUTING.md`); every issue assigned (`assign-issues.yaml`).

Departures from the Eudoxys guidelines, as in `arras`: the `src/` layout,
the documentation at `arras-energy.github.io` rather than `eudoxys.com`,
and no `"eudoxys"` keyword (not a Eudoxys package; not installed with
`epm`).

## Module layout

```
src/reliability/      gridlabd reliability module, entry point reliability:load
  __init__.py      package docs; load(model), classes(), init/precommit/presync/sync/postsync/commit/finalize(name,t)
  myclass.py       Myclass: class myclass (TEMPLATE example; replace)
  _base.py         ReliabilityClass: registration shared by the classes
  _common.py       messages, per-object state; names from arras._core
  _test/           pytest tests
    data/          gridlabd reliability autotests ported to arras
  _validate/       class definitions compared with gridlabd's source (1.6)
    data/          classes extracted from gridlabd's source
```

Dependencies on `arras`:

```mermaid
graph LR
  reliability --> arras.model
  reliability --> arras.module
  reliability --> arras.oclass
  reliability --> arras.runner
  reliability --> arras._core
```

## Contracts

| function | called by | does |
|---|---|---|
| `load(model)` | `arras.model.Model.load_module("reliability")` (entry point) | loads the module in `Module.registry`; registers the classes (once per process); creates the `reliability::` globals in the model |
| `init`, `precommit`, `presync`, `sync`, `postsync`, `commit`, `finalize` `(name, t)` | the class event handlers | the event of the object's class; raises `ReliabilityError` outside a run or for an object of another module |
| `classes()` | users | the registered classes of module `reliability`, in registration order |

## Dependencies

| need | status |
|---|---|
| `arras` | ✔ `arras-energy/arras` `main`, with `arras._core` (`arras` decision 1.16), `Runner.setexitcode()` (2.14), and `Model.module_installer` (6.17) |
| `arras-assert` | test only: the ported autotests load `module assert;` (1.3) |
| third-party packages | none |
| `gridlabd` install | not needed; the validation reads gridlabd's source through the committed extract (1.6) |

## Known issues to handle

- The package imports the private `arras._core`; a change to it in `arras`
  can break this package. This repository's CI tests `arras` `main` after
  the merge, and weekly.

## Open questions

None at this time.
