# pylint: disable=line-too-long
# (the markdown tables in the docstring are kept one row per line)
"""Arras Energy `reliability` module

The reliability module supports studies of the reliability impacts of
technologies: `eventgen` objects fault objects of the model (powerflow
links) at random or listed times and restore them, `metrics` objects
count the customers interrupted by each event and have a module metrics
object (powerflow's `power_metrics`) compute the IEEE 1366 indices, and
`cost` objects add up the end-user costs of the outages their meters see.

The `reliability` package implements the gridlabd `reliability` module in
Python for the `arras` engine. Its objects get their behavior from class
event handlers in `arras.runner.Runner` simulations.

Syntax
------

    module reliability {
        message_flags "[QUIET|WARNING|DEBUG|VERBOSE]";
        enable_subsecond_models {TRUE,FALSE};
        maximum_event_length <seconds>;
        report_event_log {TRUE,FALSE};
        deltamode_timestep <integer>;
    }

Classes
-------

| Class | Python class | Holds |
| ----- | ------------ | ----- |
| `metrics` | `reliability.metrics.Metrics` | the customers, the indices of interest, and the report file |
| `eventgen` | `reliability.eventgen.Eventgen` | the objects it faults and the times of their events |
| `cost` | `reliability.cost.Cost` | the total cost of a meter's outages |

Globals
-------

In gridlabd's creation order:

- `reliability::message_flags`: a `set {QUIET, WARNING, DEBUG, VERBOSE}`
  of module message control flags;
- `reliability::enable_subsecond_models` (`bool`, `FALSE`): Flag to enable
  deltamode functionality in the reliability module (deltamode is not
  supported; see `reliability.eventgen`);
- `reliability::maximum_event_length` (`double[s]`, 432000 s): Maximum
  duration of any faulting event;
- `reliability::report_event_log` (`bool`, `TRUE`): Should the metrics
  object dump a logfile?;
- `reliability::deltamode_timestep` (`int32`, 10000000): Default timestep
  for reliability deltamode operations (not used);
- `default_cost_type` and the cost globals of each cost type
  (`reliability::FOOD_delay_time[h]`, ...), created by the class `cost`
  (see `reliability.cost`).

Description
-----------

Users load the module from GLM (`module reliability;`) or with
`arras.model.Model.load_module("reliability")`. The package is an
`arras.modules` entry point (see `arras.model.MODULE_ENTRY_POINTS`), so
when a model loads the module, `load()` is expected to:

1. load the module in `arras.module.Module.registry`;
2. register the classes of `CLASSES` for module `reliability` in
   `arras.oclass.Class.registry` (unless they are registered already),
   with the properties, types, keywords, defaults, flags, descriptions,
   pass configuration, and technology readiness level that gridlabd
   publishes; and
3. create the module's globals in the model.

Each class has the event handlers `on_EVENT "python:reliability.EVENT"`
for the events it handles; `init()` ... `finalize()` call the behavior
that each class's module documents. An error that gridlabd's class
functions throw is written as gridlabd's catchall writes it
(`init_CLASS(obj=ID;NAME): MESSAGE` in initialization, `sync_CLASS(...)`
in the synchronization passes), and initialization or the pass fails.

The objects that `eventgen` faults and the module metrics object of
`metrics` are objects of other modules: the classes call the functions
their classes publish (gridlabd `gl_get_function()`) as classmethods of
the behavior classes of the packages of those modules (see
`reliability.eventgen` and `reliability.metrics` for the functions and
their arguments).

Examples
--------

    >>> from arras import Model, Class
    >>> import reliability
    >>> Class.reset()
    >>> m = Model()
    >>> m.read_glm("module reliability;\\n")
    >>> [oclass.name for oclass in reliability.classes()]
    ['metrics', 'eventgen', 'cost']
    >>> m.globals.getvalue("reliability::maximum_event_length")
    432000.0
    >>> Class.reset()

Caveats
-------

- The objects get their behavior from class event handlers, so they work
  only in `arras.runner.Runner` simulations; calling the handlers outside
  a run raises `ReliabilityError`.
- `arras-powerflow` does not port faults yet (`create_fault`,
  `fix_fault`, `customer_interrupted`), so `eventgen` cannot fault
  powerflow objects; `metrics` and `cost` work with the interruptions
  written to the meters.
- See each class's module for its caveats and differences from gridlabd.

Differences from gridlabd (as of gridlabd master 076e78a, 2026-08-16)
-----------------------------------------------------------------

1. Deltamode is not supported: the module's `deltamode_desired`,
   `preupdate`, `interupdate`, and `postupdate` functions are not ported
   (see `reliability.eventgen`).

References
----------

- `arras-energy/gridlabd`: `module/reliability/` (`init.cpp`,
  `reliability.h`, and the class files), `source/gridlabd.h`
  (`INIT_MMF()`, `INIT_CATCHALL()`, `SYNC_CATCHALL()`)
- [Reliability module](https://docs.gridlabd.us/index.html?owner=arras-energy&project=gridlabd&doc=/Module/Reliability.md)
  (`docs/Module/Reliability.md`)
"""

from typing import Any

from arras.module import Module
from arras.oclass import Class

from ._common import ReliabilityError, MODULE, TS_INVALID, Throw, runner, catchall
from .metrics import Metrics
from .eventgen import Eventgen
from .cost import Cost, cost_globals

CLASSES = (Metrics, Eventgen, Cost)
"""Behavior of each class of the module, in gridlabd's registration order"""

MESSAGE_FLAGS = {"QUIET": 0x00010000, "WARNING": 0x00020000, "DEBUG": 0x00040000, "VERBOSE": 0x00080000}
"""Keywords of the `reliability::message_flags` global (gridlabd `INIT_MMF()`)"""

GLOBALS = (
    (f"{MODULE}::enable_subsecond_models", False, "bool", {"description": "Flag to enable deltamode functionality in the reliability module"}),
    (f"{MODULE}::maximum_event_length", 432000.0, "double", {"unit": "s", "description": "Maximum duration of any faulting event"}),
    (f"{MODULE}::report_event_log", True, "bool", {"description": "Should the metrics object dump a logfile?"}),
    (f"{MODULE}::deltamode_timestep", 10000000, "int32", {"description": "Default timestep for reliability deltamode operations"}),
)
"""Globals of gridlabd's `init()` after `message_flags`: name, value, type,
and `Globals.create()` options"""

__all__ = ["ReliabilityError", "Metrics", "Eventgen", "Cost", "load", "classes", "init",
    "precommit", "presync", "sync", "postsync", "commit", "finalize", "CLASSES", "GLOBALS",
    "MESSAGE_FLAGS", "metrics", "eventgen", "cost"]

def load(model:Any) -> None:
    """Load the module into a model (the `arras.modules` entry point that
    `arras.model.Model.load_module()` calls)

    Arguments
    ---------
    - `model`: `arras.model.Model` that loads the module

    Exceptions
    ----------
    - `arras.oclass.ClassError`: a class of the module cannot be registered
    """
    module = Module.load(MODULE)
    for cls in CLASSES:
        if Class.find(cls.NAME, module=MODULE) is None:
            cls.register(module)
    globs = model.globals
    name = f"{MODULE}::message_flags"
    if not globs.isdefined(name):
        globs.create(name, None, ptype="set", keywords=MESSAGE_FLAGS,
            description="module message control flags")
    for name, value, ptype, options in GLOBALS + tuple(cost_globals()):
        if not globs.isdefined(name):
            globs.create(name, value, ptype=ptype, **options)

def classes() -> list[Class]:
    """Classes registered for the module, in registration order"""
    return [oclass for oclass in Class.registry if oclass.module == MODULE]

_BY_NAME = {cls.NAME: cls for cls in CLASSES}

def _behavior(model:Any, name:str) -> Any:
    """Behavior of an object: that of its class, or of the nearest class it
    inherits from that the module defines"""
    oclass = model.objects[name].oclass
    while oclass is not None:
        if oclass.module == MODULE and oclass.name in _BY_NAME:
            return _BY_NAME[oclass.name]
        oclass = getattr(oclass, "parent", None)
    raise ReliabilityError(f"object '{name}' is not a {MODULE} object")

def _call(event:str, name:str, t:int) -> Any:
    model = runner().model
    cls = _behavior(model, name)
    try:
        return getattr(cls, event)(model, name, t)
    except Throw as err:
        if event == "init":
            catchall("init", model, name, err)
            return False
        catchall("sync" if event in ("presync", "sync", "postsync") else event, model, name, err)
        return TS_INVALID

def init(name:str, t:int) -> bool:
    """`on_init` event handler

    Exceptions
    ----------
    - `ReliabilityError`: no simulation is running, or the object is not a
      reliability object
    """
    return _call("init", name, t)

def precommit(name:str, t:int) -> int:
    """`on_precommit` event handler (exceptions: see `init()`)"""
    return _call("precommit", name, t)

def presync(name:str, t:int) -> int:
    """`on_presync` event handler (exceptions: see `init()`)"""
    return _call("presync", name, t)

def sync(name:str, t:int) -> int:
    """`on_sync` event handler (exceptions: see `init()`)"""
    return _call("sync", name, t)

def postsync(name:str, t:int) -> int:
    """`on_postsync` event handler (exceptions: see `init()`)"""
    return _call("postsync", name, t)

def commit(name:str, t:int) -> int:
    """`on_commit` event handler (exceptions: see `init()`)"""
    return _call("commit", name, t)

def finalize(name:str, t:int) -> None:
    """`on_finalize` event handler (exceptions: see `init()`)"""
    _call("finalize", name, t)
