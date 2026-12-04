Testing
-------

From the repository root:

	python3.12 -m venv .venv
	. .venv/bin/activate
	pip install -e . pytest
	pip install --no-deps "arras-assert @ git+https://github.com/arras-energy/arras-assert" \
	  "arras-tape @ git+https://github.com/arras-energy/arras-tape"
	pip install "arras-powerflow @ git+https://github.com/arras-energy/arras-powerflow"
	pytest src/reliability/_test

The tests load `module assert;`, `module powerflow;` (the meters,
`power_metrics`, and `fault_check`), and `module tape;` (players and
recorders), so `arras-assert`, `arras-powerflow`, and `arras-tape` must be
installed (`--no-deps` keeps the installed `arras`; `arras-powerflow` is
installed with its dependencies, `numpy`, `scipy`, and `arras-pypower`,
which `arras` no longer provides, arras-energy/arras#131); the repository's
`conftest.py` turns `arras` module installs off, so the tests install
nothing. The package must be installed (editable or not), because `Model`
finds the module through the `arras.modules` entry point in
`pyproject.toml`. The tests use no network and no credentials, and finish
in about five seconds.

`conftest.py` runs each test in an empty temporary folder with empty
`arras.oclass.Class.registry` and `arras.module.Module.registry`, ignores
the `data` folder when collecting tests, and provides helpers (the
`helpers` fixture): `model()` and `run()` (GLM text after a clock and
`module reliability;`), `copy_data()` (the test data into the working
folder), `lines()`, `NETWORK` (a minimal powerflow network with a swing
node, a `fault_check`, a `power_metrics` object `pm`, and the customer
meters `m1` and `m2` of group `CUSTOMERS`), `DRIVER` and `Driver`
(property writes at given times, made before the presync pass). The
`faults` fixture registers the stand-in module `faults`, whose class
`test_link` (behavior `Link`) publishes `create_fault`, `fix_fault`, and
`clear_fault`: they interrupt and restore the meters its `customers` and
`secondary` list, report `device` as the protective device and `repair`
as the repair time, fail when `fail` is 1, and record their calls in
`Link.CALLS`. It stands in for the powerflow links, whose faults are not
ported.

test_reliability_module.py
-----------------------

The package docstring examples and those of each class module (`MODULES`)
and the README examples run as doctests; `module reliability;` registers the
module, its classes in gridlabd's order (`CLASSES`), and its globals, once
per process; the class definitions (including the defaults that the C++
`create()` functions set, which the validation cannot see); the handlers
fail outside a run and on objects of other modules; `function()` finds
other modules' functions through class inheritance.

test_reliability_cost.py
------------------------

`cost` objects under a player of the meter's `customer_interrupted`: the
costs of each type past its delay, the default types and
`default_cost_type`, changed cost globals, outages in progress, and the
parent checks.

test_reliability_metrics.py
---------------------------

`metrics` objects with `power_metrics`: the report header and event log
header (with and without `report_event_log` and secondary
interruptions), the report, metric interval, and annual times over a
year, metrics without interval values, and each initialization error,
including errors and failed results of the module metrics object.

test_reliability_eventgen.py
----------------------------

`eventgen` objects faulting `test_link` objects: manual events with the
event log, customer counts, and indices, protective devices, repair
times, and secondary counts, the simultaneous fault limit, long and
short outages, the maximum event length and minimum time step, no
parent, initialization errors, deltamode, failed and missing fault
functions; random events (repeatable for a seed, within their
distributions and the maximum outage, regenerated when the parameters
change); the controlled switch; events added with `add_event()`;
external events and their parse errors; and the means of gridlabd's
distributions and their parameter errors.

test_reliability_autotest.py
-------------------------

Runs each ported gridlabd autotest (`data/test_*.glm`) in its own folder:
the `_err` files must fail with the exit code and first error of `ERRORS`,
the others must succeed with no error or warning lines. Checks that every
gridlabd autotest is ported or listed in `NOT_PORTED`, and the cost total
that `test_cost.glm` records.

test_validate_classes.py
------------------------

Runs `../_validate/validate_classes.py` and checks that it finds only the
differences recorded in `../_validate/README.md` (`EXPECTED`), that it
reports a changed class definition, and that `extract_classes.py` reads a
synthetic publish block correctly.
