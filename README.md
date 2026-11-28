[![Validation](https://github.com/arras-energy/arras-reliability/actions/workflows/validate.yaml/badge.svg)](https://github.com/arras-energy/arras-reliability/actions/workflows/validate.yaml)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Farras-energy.github.io%2Farras-reliability%2Fcoverage%2Fbadge.json)](https://arras-energy.github.io/arras-reliability/coverage/)
[![Documentation](https://github.com/arras-energy/arras-reliability/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/arras-energy/arras-reliability/actions/workflows/deploy-pages.yml)

# arras-reliability

The gridlabd `reliability` module for [Arras Energy](https://www.arras.energy/), implemented in Python for the [`arras`](https://github.com/arras-energy/arras) engine. The package provides the class `myclass` and the `reliability::message_flags` global, as gridlabd's `module/reliability` publishes them.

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

A model loads the module as gridlabd does, with `module reliability;`:

```python
>>> from arras import Model, Runner
>>> m = Model()
>>> m.read_glm("""
... clock { timezone "UTC"; starttime "2020-01-01 00:00:00"; stoptime "2020-01-01 02:00:00"; }
... module reliability;
... object myclass { name "c1"; step 5 W; }
... """)
>>> Runner(model=m).returncode
0
>>> m.get_property("c1", "value")
'10 W'
```

The classes of the module, in gridlabd's registration order:

```python
>>> import reliability
>>> [oclass.name for oclass in reliability.classes()]
['myclass']
```

## Maintenance

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e . pytest pytest-cov
pip install --no-deps "arras-assert @ git+https://github.com/arras-energy/arras-assert"  # the autotests load module assert
pytest --cov                                          # tests, with coverage
python3 src/reliability/_validate/validate_classes.py    # classes against gridlabd's
python3 .github/check_manifest.py                     # MANIFEST.md covers every file
make docs                                             # documentation in docs/
```

To test with an `arras` working copy rather than its `main`, install it first (`pip install -e ../arras`); `pip` keeps it. See `src/reliability/_test/README.md` for what the tests check and `src/reliability/_validate/README.md` for the validation. The coverage report for `main` is published at https://arras-energy.github.io/arras-reliability/coverage/.

Contributors: see [CONTRIBUTING.md](CONTRIBUTING.md). The design and its decisions are in [DESIGN.md](DESIGN.md), and a map of the files in [MANIFEST.md](MANIFEST.md).

## Source Code Repositories

See https://github.com/arras-energy for the project's repositories.
