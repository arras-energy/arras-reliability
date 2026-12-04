[![Validation](https://github.com/arras-energy/arras-reliability/actions/workflows/validate.yaml/badge.svg)](https://github.com/arras-energy/arras-reliability/actions/workflows/validate.yaml)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Farras-energy.github.io%2Farras-reliability%2Fcoverage%2Fbadge.json)](https://arras-energy.github.io/arras-reliability/coverage/)
[![Documentation](https://github.com/arras-energy/arras-reliability/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/arras-energy/arras-reliability/actions/workflows/deploy-pages.yml)

# arras-reliability

The gridlabd `reliability` module for [Arras Energy](https://www.arras.energy/), implemented in Python for the [`arras`](https://github.com/arras-energy/arras) engine. The package provides the classes `metrics` (customer interruptions and IEEE 1366 reliability indices, computed by a powerflow `power_metrics` object, with a report file), `eventgen` (random, manual, added, and external fault events), and `cost` (end-user outage costs of a triplex meter's customer), and the module's globals, as gridlabd's `module/reliability` publishes them.

The powerflow module (`arras-powerflow`) does not port faults yet: its links do not publish `create_fault` and `fix_fault`, and its meters do not set `customer_interrupted`. Until it does, `eventgen` cannot fault powerflow objects, and `metrics` and `cost` work with the interruptions written to the meters (by a player, for example). See the documentation of each class for the functions it calls and the differences from gridlabd.

## Documentation

See https://arras-energy.github.io/arras-reliability for the classes, their properties and behavior, and the differences from gridlabd.

See https://arras-energy.github.io/arras for the `arras` engine, and https://docs.gridlabd.us/ for HiPAS GridLAB-D.

## Installation

`arras` installs this package itself the first time a model loads the module (`module reliability;`) and no installed package provides it: it finds this repository, `arras-energy/arras-reliability`, and installs it with `pip` into the running Python (see `arras.model.install_module()`). To install it ahead of time, for example on a computer without network access at run time:

```bash
pip install "arras-reliability @ git+https://github.com/arras-energy/arras-reliability"
```

The package needs Python 3.12 and `arras`, which `pip` installs from `arras-energy/arras` when it is not installed already. An installed `arras` is kept.

## Example

A model loads the module as gridlabd does, with `module reliability;`. Here a `cost` object adds up the costs of a ten-hour outage of its meter's customer, which a player writes (`module tape;`, from `arras-tape`):

```python
>>> from arras import Model, Runner
>>> with open("outage.csv", "w") as fh:
...     _ = fh.write("2020-01-01 01:00:00,TRUE\n2020-01-01 11:00:00,FALSE\n")
>>> m = Model()
>>> m.read_glm("""
... clock { timezone "UTC"; starttime "2020-01-01 00:00:00"; stoptime "2020-01-02 00:00:00"; }
... module powerflow;
... module reliability;
... module tape;
... object triplex_meter { name "m"; phases AS; nominal_voltage 120; bustype SWING;
...     object player { file "outage.csv"; property "customer_interrupted"; }; }
... object cost { name "c"; parent "m"; type "FOOD|LIGHTS"; }
... """)
>>> Runner(model=m).returncode
0
>>> m.get_property("c", "total")
'187.0'
```

The classes of the module, in gridlabd's registration order:

```python
>>> import reliability
>>> [oclass.name for oclass in reliability.classes()]
['metrics', 'eventgen', 'cost']
```

## Maintenance

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e . pytest pytest-cov
pip install --no-deps "arras-assert @ git+https://github.com/arras-energy/arras-assert" \
  "arras-tape @ git+https://github.com/arras-energy/arras-tape"  # the tests load modules assert, powerflow, and tape
pip install "arras-powerflow @ git+https://github.com/arras-energy/arras-powerflow"
pytest --cov                                          # tests, with coverage
python3 src/reliability/_validate/validate_classes.py    # classes against gridlabd's
python3 .github/check_manifest.py                     # MANIFEST.md covers every file
python3 .github/datamodel.py                          # DATAMODEL.json and DATAMODEL.md from the classes
make docs                                             # documentation in docs/
```

To test with an `arras` working copy rather than its `main`, install it first (`pip install -e ../arras`); `pip` keeps it. See `src/reliability/_test/README.md` for what the tests check and `src/reliability/_validate/README.md` for the validation. The coverage report for `main` is published at https://arras-energy.github.io/arras-reliability/coverage/.

Contributors: see [CONTRIBUTING.md](CONTRIBUTING.md). The design and its decisions are in [DESIGN.md](DESIGN.md), a map of the files in [MANIFEST.md](MANIFEST.md), and the data dictionary of the classes in [DATAMODEL.json](DATAMODEL.json), with its Mermaid diagrams in [DATAMODEL.md](DATAMODEL.md).

## Source Code Repositories

See https://github.com/arras-energy for the project's repositories.
