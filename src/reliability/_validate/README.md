Validation
----------

## Classes

Are the classes that the package registers the classes that gridlabd's
`module/reliability` publishes? The behavior is validated by the gridlabd
autotests ported to `../_test/data/`; this compares the class definitions
themselves.

Without a gridlabd build, the reference is gridlabd's C++ source rather
than `gridlabd --modhelp=json reliability` (decision 1.6).
`extract_classes.py` reads the source and writes the classes it publishes
to `data/gridlabd_classes.json`; `validate_classes.py` compares that file
with the classes the package registers. `ORDER` in `extract_classes.py`
lists the source files that register classes (`metrics.cpp`,
`eventgen.cpp`, `cost.cpp`, in `init()`'s order). Run them from the
repository root, with the package installed:

	python3 src/reliability/_validate/extract_classes.py GRIDLABD_DIR COMMIT > src/reliability/_validate/data/gridlabd_classes.json
	python3 src/reliability/_validate/validate_classes.py [GRIDLABD_CLASSES_JSON]

`validate_classes.py` prints one line per difference and the number of
differences, which is also its exit code. `../_test/test_validate_classes.py`
runs it and checks that it finds only the differences recorded below.

### Inputs

| Input | File | Basis |
| ----- | ---- | ----- |
| gridlabd classes | `data/gridlabd_classes.json` | `extract_classes.py` on [arras-energy/gridlabd](https://github.com/arras-energy/gridlabd) `master` at 076e78a6c16b2fbe472a31854f87bfee6deae5a9 (2026-08-16), extracted 2026-11-28: `module/reliability/metrics.cpp`, `eventgen.cpp`, `cost.cpp`; 3 classes, 23 properties (6, 15, 2) |
| arras classes | the installed `reliability` package | `load()` into an empty `arras.model.Model` |

### Procedure

1. Extract (once per gridlabd version): for each class registered by the
   files of `ORDER`, in registration order, take the pass configuration
   and `trl` of `gl_register_class()` or `gld_class::create()`, then the
   properties of each `gl_publish_variable()` call and `PUBLISH_STRUCT()`
   macro in source order: name, unit, type, flags, keywords, `PT_DEFAULT`,
   and `PT_DESCRIPTION`. Comments and `#if 0` blocks are skipped. An
   unknown publish option stops the extraction.
2. Reset `arras.oclass.Class.registry` and load the module into an empty
   model (`Model.load_module("reliability")`).
3. Compare the class order, and for each class its pass configuration,
   `trl`, and properties in order: type, unit, flags (except `CHARSET`),
   keywords (names, values, and order), the default where the source
   publishes one (numbers compared as numbers), and the description.

### Results

2026-11-28, `arras-reliability` against gridlabd 076e78a: **0
differences** in the class order, pass configurations (including
`AUTOLOCK`), readiness levels, and the properties' names, order, types,
units, flags, keywords, and descriptions. gridlabd's source publishes no
`PT_DEFAULT`, so no default is compared; the defaults that the `create()`
functions set are checked by `../_test/test_reliability_module.py`.

### Known gaps

- The extractor reads the publish calls, not a running gridlabd, so it
  cannot see properties published at run time or defaults that `create()`
  sets; `../_test/test_reliability_module.py` checks those by hand.
- The globals are created with `gl_global_create()` and are not
  extracted; `../_test/test_reliability_module.py` tests them.
- Re-extract when the gridlabd reference version changes, and update this
  README and the expected differences in the test.

## References

1. `arras-energy/gridlabd`: `module/reliability/`, `source/class.cpp`
   (`class_register()`), `source/gridlabd.h` (`PUBLISH_STRUCT()`).
