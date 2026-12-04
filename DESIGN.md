# arras-energy/arras-reliability — package design (draft 1)

Status: package decisions (group 1) from `arras-energy/arras-module-template`,
2026-11-28; module decisions (group 16) written with the port of the
classes, 2026-11-28 (to be agreed with the maintainer).

## Purpose

`arras-reliability` is the gridlabd `reliability` module for the `arras` engine of
Arras Energy (HiPAS GridLAB-D), as a distribution of its own. It provides
the top-level package `reliability`, which registers the module's classes and
`reliability::` globals when a model loads the module (`module reliability;`),
and gives their objects the behavior of gridlabd's `module/reliability` in
`arras.runner.Runner` simulations. The module never lived in `arras`; its
decisions are group 16, the next group number after those of `arras`
(groups 8 to 15 are the modules that moved out of it), so that citations
do not collide.

Excluded: the `arras` engine itself (models, classes, the runner, the
find-expression subset `arras._find`, and the core behavior of
`arras._core`), which is in
[arras-energy/arras](https://github.com/arras-energy/arras), and the
faults of the objects that `eventgen` faults and the indices that
`metrics` reports, which are the faulted objects' and the module metrics
object's modules (powerflow: link faults, `customer_interrupted`,
`power_metrics`, in
[arras-energy/arras-powerflow](https://github.com/arras-energy/arras-powerflow)).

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
| 1.3 | Tests are fast and self-contained: no network, no credentials, no gridlabd install. The repository `conftest.py` turns `arras` module installs off. Coverage is reported but has no threshold. The README examples and the module docstring examples run as doctests. The ported autotests and the tests load `module assert;`, `module powerflow;`, and `module tape;`, so `arras-assert`, `arras-powerflow`, and `arras-tape` are test dependencies, not listed in `requirements.txt`, installed by CI with `--no-deps` except `arras-powerflow`, which is installed with its dependencies (`numpy`, `scipy`, `arras-pypower`), which `arras` no longer provides (arras-energy/arras#131) (edited 2026-11-28: `arras-powerflow` and `arras-tape` added; 2026-12-03: `arras-powerflow` with its dependencies). |
| 1.4 | Python 3.12 only (`requires-python = "== 3.12.*"`), as `arras`. CI pins `ubuntu-24.04` and Python 3.12, installs the package non-editable (with `arras` from its `main`), checks `MANIFEST.md`, runs pylint (informational) and the tests with coverage, and runs weekly as well, because `arras` changes without a push here. |
| 1.5 | Documentation is pdoc from the docstrings, published with the coverage report at https://arras-energy.github.io/arras-reliability after Validation passes on `main`. The docstring style is `arras`'s (decision 1.7 there): Syntax, a spec-style Description, Examples with real output, Caveats, Differences from gridlabd, References. |
| 1.6 | Validation compares the classes the package registers with the classes gridlabd's C++ source publishes, extracted by a script (`src/reliability/_validate/extract_classes.py`) into `src/reliability/_validate/data/gridlabd_classes.json`, since there is no gridlabd build to run `--modhelp`; the differences found are recorded in `src/reliability/_validate/README.md` and checked by a test, so a change in the class definitions shows up as a test failure. Behavior is validated by the ported gridlabd autotests (`src/reliability/_test/data/`). |
| 1.7 | One module per class, with one public class whose `NAME` is the gridlabd class name, derived from `_base.ReliabilityClass`, which registers the class from its `NAME`, `PASSCONFIG`, `TRL`, `PROPERTIES`, and `EVENTS`. Object behavior comes from class event handlers `python:reliability.EVENT` (`arras` decision 2.6), which dispatch to the classmethod `EVENT(model, name, t)` of the object's class. Shared code is in private modules: `_base.py` (registration), `_common.py` (messages, catchall messages, per-object state, the functions of other modules' objects, and the names imported from `arras._core` and `arras._values`). |
| 1.8 | Errors raise `ReliabilityError` (an `arras.exceptions.ArrasException`); object errors are written as `gl_error()` writes them and end the run with `RUNERR` (`Runner.setexitcode()`, `arras` decision 2.14), as gridlabd's `output_error()` does. |
| 1.9 | The data dictionary of the module's classes is generated, not written: `.github/datamodel.py` loads the module named by the `arras.modules` entry point into an empty `arras.model.Model` and writes `DATAMODEL.json` (the module globals and, for each class in registration order, its parent, Python class, summary from its module docstring, pass configuration, TRL, event handlers, and published properties with type, unit, keywords, access, flags, default, description, and, for `object` properties, the classes referred to) and `DATAMODEL.md` (Mermaid class diagrams: an overview of inheritance and references, then the classes with their properties, split by `GROUPS` when a diagram would exceed Mermaid's default 50,000-character limit). gridlabd does not publish the class an `object` property refers to, so `REFERENCES` in the script lists it for every `object` property (`module:class` for another module's class, an empty list for any object); the script fails when an `object` property has no entry, an entry names no `object` property, or a diagram is too large. A default under the user's home folder is written with `~`, so that the files do not depend on the machine that writes them. CI runs it with `--check`, which fails when either file differs from what the script writes, so a class change is merged with its data dictionary. Only `REFERENCES` and `GROUPS` are specific to a module; the rest of the script is the same in every module repository (arras-energy/arras-reliability#3, from arras-energy/arras-module-template#1). |

### 16. The `reliability` module

| # | Decision |
|---|---|
| 16.1 | The package registers gridlabd's three classes in registration order, `metrics`, `eventgen`, `cost`, with their published properties, keywords (in reverse publication order), pass configurations, and readiness levels, and the defaults their `create()` functions set; and the globals in gridlabd's creation order: `reliability::message_flags`, the four globals of `init()`, then those of the `cost` constructor (`default_cost_type`, without the module prefix, and `reliability::X_delay_time[h]`, `X_fixed_cost[$]`, `X_variable_cost[$/h]` for each cost type, with the unit text in the name and no unit, as gridlabd names them). The validation finds no difference (1.6). |
| 16.2 | gridlabd's `gl_get_function(obj, NAME)` is a classmethod `NAME` of the behavior class of the object's class (or of the nearest class it inherits from), found in the package of that class's module, which the model loaded: its `_common.BEHAVIORS` (as `arras-powerflow`) or its `_BY_NAME` (as the packages made from the module template) (`_common.function()`). Arguments that gridlabd passes as pointers to results are results: `create_fault(model, name, fault_type, implemented_fault, extra) -> (result, protective_device, implemented_fault, repair_time)`, `fix_fault(model, name, implemented_fault, extra) -> (result, implemented_fault, fault_name)`, `clear_fault(model, name, implemented_fault) -> (result, implemented_fault, fault_name)`; the module metrics object's functions are those `arras-powerflow`'s `power_metrics` publishes (`init_reliability`, `reset_interval_metrics`, `reset_annual_metrics`, `calc_metrics`, `logfile_extra`). An `arras` exception the function raises reaches the caller's catchall, as a `GL_THROW()` does in gridlabd. The package imports no other module package, so it depends on none (1.1). |
| 16.3 | `GL_THROW()` in a class function is the exception `_common.Throw`, which the event handler writes as gridlabd's `INIT_CATCHALL()` (`init_CLASS(obj=ID;NAME): MESSAGE`, initialization fails) or `SYNC_CATCHALL()` (`sync_CLASS(...)`, the pass returns `TS_INVALID`) writes it. |
| 16.4 | gridlabd's object clock `t0`, which the `metrics` and `eventgen` postsync passes set, is kept by each object as the time of its previous postsync pass (`arras` sets object clocks at commit, so a pass that asks for another pass at the same time would not see its own clock advance and would iterate to the limit). |
| 16.5 | Deltamode is not supported: an `eventgen` with the `DELTAMODE` flag fails at initialization when `reliability::enable_subsecond_models` is set, and the module's deltamode functions are not ported (`arras` warns that deltamode is not supported). Without the flag set, gridlabd's warning is kept and the event runs in whole seconds, as gridlabd does then. Listed (1.4 of `arras`). |
| 16.6 | Random times come from a `random.Random` per `eventgen` seeded by `randomseed` and the object's id, with gridlabd's formulas for each distribution (`source/random.cpp`), so a model repeats its events for a seed but not gridlabd's. Listed. |
| 16.7 | Fixed and listed: the `metrics` call of `calc_metrics` without secondary interruptions passes 0 secondary interruptions (gridlabd passes six arguments to a seven-argument function); an added event that follows one removed is handled in the same pass (gridlabd's list traversal skips it); a manual time that is not valid and a `controlled_switch` that names no object fail with their own messages; external event types are not truncated. |
| 16.8 | Of gridlabd's nine autotests, `test_cost.glm` is ported (a player writes the meter's `customer_interrupted`); the others fault powerflow objects or test deltamode and are not ported until `arras-powerflow` ports faults (`create_fault`, `fix_fault`, `customer_interrupted`, and the `fault_check` that accepts an `eventgen`). The behavior of `metrics` and `eventgen` is tested with a stand-in module `faults` whose class `test_link` publishes the fault functions and interrupts powerflow meters, and with `arras-powerflow`'s `power_metrics`. |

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
  metrics.py       Metrics: class metrics (customers, indices, report file)
  eventgen.py      Eventgen: class eventgen (fault events); gridlabd's random distributions
  cost.py          Cost: class cost (outage costs); the cost globals
  _base.py         ReliabilityClass: registration shared by the classes
  _common.py       messages, catchall, per-object state, functions of other modules' objects (16.2); names from arras._core and arras._values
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
  reliability --> arras._values
  reliability --> arras._find
  reliability -. "functions (16.2)" .-> powerflow
```

## Contracts

| function | called by | does |
|---|---|---|
| `load(model)` | `arras.model.Model.load_module("reliability")` (entry point) | loads the module in `Module.registry`; registers the classes (once per process); creates the `reliability::` globals in the model |
| `init`, `precommit`, `presync`, `sync`, `postsync`, `commit`, `finalize` `(name, t)` | the class event handlers | the event of the object's class; raises `ReliabilityError` outside a run or for an object of another module |
| `classes()` | users | the registered classes of module `reliability`, in registration order |
| `Eventgen.add_event(model, name, obj_to_fault, event_type, fail_time, rest_length, implemented_fault, fault_state)` | other modules' objects (gridlabd's published `add_event`; powerflow fuses and switches) | adds an event to an `eventgen`; returns 1 |
| `create_fault`, `fix_fault`, `clear_fault` of the faulted objects' behavior classes | `eventgen` (16.2) | induce and repair faults |
| `init_reliability`, `reset_interval_metrics`, `reset_annual_metrics`, `calc_metrics`, `logfile_extra` of the module metrics object's behavior class | `metrics` (16.2) | compute the indices |

## Dependencies

| need | status |
|---|---|
| `arras` | ✔ `arras-energy/arras` `main`, with `arras._core` (`arras` decision 1.16), `Runner.setexitcode()` (2.14), and `Model.module_installer` (6.17) |
| `arras-assert`, `arras-tape` | test only: the ported autotests load `module assert;` and `module tape;` (1.3) |
| `arras-powerflow` | test only (1.3): `power_metrics` and the meters; faults (`create_fault`, `fix_fault`, `clear_fault` on links, `customer_interrupted` and `customer_interrupted_secondary` set by the solution) are not ported there yet, and its `fault_check` rejects an `eventgen` object as `eventgen_object` (it asks `powerflow._common.isa()`, which answers for powerflow classes only), so models that fault powerflow objects fail; to be filed in `arras-energy/arras-powerflow` |
| `arras._find`, `arras._values` | ✔ (`arras` decisions 1.15, 1.18): customer and target groups, property values |
| third-party packages | none |
| `gridlabd` install | not needed; the validation reads gridlabd's source through the committed extract (1.6) |

## Known issues to handle

- The package imports the private `arras._core`; a change to it in `arras`
  can break this package. This repository's CI tests `arras` `main` after
  the merge, and weekly.
- The functions of other modules' objects are found through their
  packages' private behavior tables (16.2); a change to those tables in
  `arras-powerflow` can break the lookup.

## Open questions

None at this time.
