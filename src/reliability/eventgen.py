# pylint: disable=line-too-long,too-many-lines
# (the markdown tables in the docstring are kept one row per line)
"""Event generator (class `eventgen`)

An `eventgen` object faults objects of the model (powerflow links) and
restores them, at random times drawn from failure and restoration
distributions, at the times of a manual list, or as other objects and
external programs ask, and reports each ended event to its parent
`metrics` object.

Syntax
------

    module reliability {
        maximum_event_length <seconds>;         // default 432000 (5 days)
        enable_subsecond_models {TRUE,FALSE};   // deltamode: not supported
    }
    object eventgen {
        parent <metrics>;
        fault_type "<fault type>";              // e.g. "SLG-A", "TLL", "FUS-ABC", "SW-AC"
        // random events
        target_group "<find expression>";
        failure_dist {UNIFORM,NORMAL,LOGNORMAL,BERNOULLI,PARETO,EXPONENTIAL,RAYLEIGH,WEIBULL,GAMMA,BETA,TRIANGLE};
        failure_dist_param_1 <real>;
        failure_dist_param_2 <real>;
        restoration_dist {...};
        restoration_dist_param_1 <real>;
        restoration_dist_param_2 <real>;
        max_outage_length <seconds>;
        max_simultaneous_faults <integer>;      // -1: no limit
        // or manual events
        manual_outages "<object>,<fault time>,<restoration time>[,...]";
        // or a controlled switch
        controlled_switch "<switch>";
        switch_state {0,1};
        // or external events
        use_external_faults {TRUE,FALSE};
        external_fault_event "<JSON>";
    }

Properties
----------

| Property | Type | Default | Description |
| -------- | ---- | ------- | ----------- |
| `target_group` | `char1024` | | find expression of the objects faulted at random (empty: manual events) |
| `fault_type` | `char256` | | type of the faults induced |
| `failure_dist` | `enumeration` | `EXPONENTIAL` | distribution of the times to failure |
| `restoration_dist` | `enumeration` | `PARETO` | distribution of the times to restoration |
| `failure_dist_param_1` | `double` | `3.85802e-07` (1/30 days) | first parameter of `failure_dist` |
| `failure_dist_param_2` | `double` | `0` | second parameter of `failure_dist` |
| `restoration_dist_param_1` | `double` | `1` | first parameter of `restoration_dist` |
| `restoration_dist_param_2` | `double` | `1.00027785496` | second parameter of `restoration_dist` |
| `manual_outages` | `char1024` | | manual events: object, fault time, restoration time, ... |
| `max_outage_length` | `double[s]` | `432000 s` | longest random outage |
| `max_simultaneous_faults` | `int32` | `-1` | most faults in progress at once (-1: no limit) |
| `controlled_switch` | `char256` | | Name of a switch to manually fault/un-fault |
| `switch_state` | `int32` | `1` | Current state (1=closed, 0=open) for the controlled switch |
| `external_fault_event` | `char1024` | | This variable is populated from external programs with a fault they would like to add/remove to the system. |
| `use_external_faults` | `bool` | `FALSE` | Boolean to let the object know to check for faults messages from an external source. |

The distribution parameters are those of gridlabd's random numbers
(`UNIFORM` a, b; `NORMAL` mean, standard deviation; `LOGNORMAL` geometric
mean, geometric standard deviation; `BERNOULLI` p; `PARETO` minimum, k;
`EXPONENTIAL` lambda; `RAYLEIGH` sigma; `WEIBULL` lambda, k; `GAMMA`
alpha, beta; `BETA` alpha, beta; `TRIANGLE` a, b), in seconds.

Description
-----------

At initialization an `eventgen` object is expected to:

1. warn (`eventgen:NAME - minimum_timestep set - all events at least 1
   minimum step long`) when `minimum_timestep` is more than 1 s, and then
   raise `max_outage_length` and `reliability::maximum_event_length` to
   at least one step;
2. warn when it has the `DELTAMODE` flag without
   `reliability::enable_subsecond_models`, and fail with it (deltamode is
   not supported);
3. limit `max_outage_length` to `reliability::maximum_event_length`, with
   a warning, and round it down to whole seconds;
4. warn when it has no parent (metrics are not calculated), and fail when
   its parent is not a `metrics` object;
5. without `use_external_faults`: with an empty `target_group`, read
   `manual_outages` as triplets of an object name, a fault time, and a
   restoration time (failing when the list is empty, is not in triplets,
   names an object that is not found, or has a fault time before the
   start time or a time that is not valid), warning when an outage is
   longer than `max_outage_length` and lengthening outages shorter than
   the minimum time step, with a warning; otherwise find the objects of
   `target_group` (failing when it finds none) and draw each one's time to
   failure and time to restoration (at most `max_outage_length`);
6. warn when it can induce more than one fault at once and has a metrics
   parent, and fail when `max_simultaneous_faults` is 0 or less than -1.

In its presync pass (`t` the time step, `t0` the time of its previous
postsync pass, gridlabd's object clock), without
`use_external_faults`, it is expected to:

1. when `controlled_switch` is set and `switch_state` changed, write
   `Switch NAME changing status to STATE at t0 going to t` and add an
   event on the switch (`SW-ABC`): its repair, started 50 s before `t0`,
   when closed, or a fault at `t0` without restoration when open;
2. at its first pass, schedule each random object's failure at `t` plus
   its time to failure;
3. when the distributions or their parameters changed, draw new times for
   the objects not in a fault (`Distribution parameters changed for NAME`,
   verbose);
4. when an event is due, fault each object whose failure time has come
   (`create_fault`), unless `max_simultaneous_faults` faults are in
   progress (then a random object draws a new failure time, and a manual
   event is dropped with the warning `Manual event N of eventgen:NAME
   exceeded the simultaneous fault limit and was ignored`), scheduling its
   restoration at `t` plus its time to restoration (random) or at the
   listed time (manual), plus the repair time `create_fault` returns; and
   restore each object whose restoration time has come (`fix_fault`),
   report the event to the metrics parent, and draw its next failure
   (random) or drop it (manual); then do the same for the events added by
   other objects (`add_event()`) and the switch, an event with no
   restoration being dropped once its fault is induced;
5. return the next failure or restoration time as a soft event, or
   `NEVER`.

With `use_external_faults`, `external_fault_event` holds a JSON object
whose values are events (`name`, `type`, `fault_object`): a new name is
an event to induce (`create_fault`), a known name an event to clear
(`clear_fault`); the property is emptied once read, and an object that is
not found is ignored with a warning. The events of `add_event()` are
still handled.

Before an object faults, the parent's interrupted customers are counted;
in the postsync pass, the events induced at this time step get the
difference from the count after the faults as their customer counts
(the count after, with a warning, when negative).

Faulted objects
---------------

The functions an `eventgen` calls on the objects it faults are
classmethods of the behavior classes of their classes (gridlabd
`gl_get_function()`), with these arguments and results:

- `create_fault(model, name, fault_type, implemented_fault, extra)`:
  returns `(result, protective_device, implemented_fault, repair_time)`,
  `result` 0 on failure, `protective_device` the name of the object that
  operates (or `None`), `implemented_fault` the code of the fault induced,
  and `repair_time` the seconds added to the restoration time;
- `fix_fault(model, name, implemented_fault, extra)`: returns `(result,
  implemented_fault, fault_name)`, `fault_name` the implemented fault
  type logged;
- `clear_fault(model, name, implemented_fault)` (external events):
  returns `(result, implemented_fault, fault_name)`.

`extra` is what the module metrics object's `init_reliability` returned
(`None` without a metrics parent). Other objects add events with
`Eventgen.add_event(model, name, obj_to_fault, event_type, fail_time,
rest_length, implemented_fault, fault_state)` (gridlabd's published
`add_event`).

Examples
--------

The powerflow links do not publish `create_fault` and `fix_fault` yet, so
a model's random or manual events fail when they are due:

    >>> from arras import Model, Class, Runner
    >>> Class.reset()
    >>> m = Model()
    >>> m.read_glm('''clock { timezone "UTC"; starttime "2020-01-01 00:00:00"; stoptime "2020-01-01 01:00:00"; }
    ... module reliability;
    ... class test_link { double x; }
    ... object test_link { name "l1"; }
    ... object eventgen { name "eg"; fault_type "SLG-A"; manual_outages "l1,2020-01-01 00:10:00,2020-01-01 00:20:00"; }
    ... ''')
    >>> r = Runner(model=m)
    >>> r.returncode
    5
    >>> r.stderr[1]
    "ERROR [2020-01-01 00:10:00 UTC]: sync_eventgen(obj=1;eg): Unable to induce event on l1 (function 'create_fault' not implemented)"
    >>> Class.reset()

Caveats
-------

- The object gets its behavior from class event handlers, so it works only
  in `arras.runner.Runner` simulations.
- `arras-powerflow` does not port faults yet: its links do not publish
  `create_fault`, `fix_fault`, and `clear_fault`, its meters do not set
  `customer_interrupted`, and its `fault_check` does not accept an
  `eventgen` object as `eventgen_object` (it asks whether the object is a
  powerflow `eventgen`). Models that fault powerflow objects fail until
  it does (arras-energy/arras-powerflow#7, #8, #9).
- Random times come from a generator per object seeded by `randomseed`
  and the object's id, so they differ from gridlabd's.

Differences from gridlabd (as of gridlabd master 076e78a, 2026-08-16)
-----------------------------------------------------------------

1. Deltamode is not supported: an `eventgen` with the `DELTAMODE` flag
   fails at initialization when `reliability::enable_subsecond_models` is
   set (gridlabd handles its events in deltamode), and the module's
   deltamode functions (`deltamode_desired`, `preupdate`, `interupdate`,
   `postupdate`, the published `interupdate_event_object`) are not
   ported.
2. An event of `add_event()` that follows one removed in the same pass is
   handled in that pass; gridlabd's list traversal skips it until the next
   pass, after leaving it out of the next event time.
3. A manual time that is not valid fails with `eventgen:NAME: manual
   outage time 'TEXT' is not valid`; gridlabd reads it as an invalid
   timestamp, so a fault time fails with the message of a time before the
   start, and a restoration time restores the object at once.
4. A `controlled_switch` that names no object fails with
   `eventgen:NAME: controlled switch SWITCH was not found`; gridlabd adds
   an event on a null object.
5. Random times come from per-object generators of Python's `random`
   module (gridlabd: its own generator), with gridlabd's formulas for each
   distribution; the warnings of gridlabd's random functions for
   parameters out of range are not written, and its errors (`k` or
   `lambda` not positive) fail the pass with their messages.
6. The functions called on the faulted objects take and return values
   (see Faulted objects) where gridlabd's take pointers.
7. External events with a `type` longer than its buffer work (gridlabd
   copies the type into a buffer one character short).

References
----------

- `arras-energy/gridlabd`: `module/reliability/eventgen.cpp`,
  `eventgen.h`, `init.cpp`, `reliability.h`, `source/random.cpp`
- [Eventgen](https://docs.gridlabd.us/index.html?owner=arras-energy&project=gridlabd&doc=/Module/Reliability/Eventgen.md)
  (`docs/Module/Reliability/Eventgen.md`)
"""

import json
import math
import random
from typing import Any

from arras._core import CoreError
from arras._find import find, FindError

from ._base import ReliabilityClass, prop, keywords
from ._common import (MODULE, TRL_DEMONSTRATED, TS_NEVER, Throw, get_state, set_state,
    get_double, get_int, get_text, set_text, gl_warning, gl_verbose, gl_output, parent, isa,
    function, flags, to_timestamp, object_id, global_bool, global_double)
from .metrics import Metrics

UNIFORM, NORMAL, LOGNORMAL, BERNOULLI, PARETO, EXPONENTIAL, RAYLEIGH, WEIBULL, GAMMA, BETA, TRIANGLE, NONE = range(12)
"""Distributions (gridlabd `DISTTYPE`)"""

DISTRIBUTIONS = keywords("UNIFORM", "NORMAL", "LOGNORMAL", "BERNOULLI", "PARETO", "EXPONENTIAL",
    "RAYLEIGH", "WEIBULL", "GAMMA", "BETA", "TRIANGLE")
"""Keywords of `failure_dist` and `restoration_dist` (`NONE` is not published)"""

_DIST_NAMES = {value: key for key, value in DISTRIBUTIONS.items()}

PI = 3.1415926535897932384626433832795
"""gridlabd `PI`"""

E = 2.7182818284590452353602874713527
"""gridlabd `E`"""

#
# gridlabd's random numbers (source/random.cpp)
#
def randunit(rng:random.Random) -> float:
    """`randunit()`: uniform in (0, 1)"""
    u = rng.random()
    while u <= 0:
        u = rng.random()
    return u

def random_value(rng:random.Random, dist:int, a:float, b:float) -> float: # pylint: disable=too-many-return-statements,too-many-branches
    """A random number of distribution `dist` with parameters `a` and `b`,
    by gridlabd's formulas

    Exceptions
    ----------
    - `Throw`: the parameters are not valid, with gridlabd's message
    """
    if dist == UNIFORM:
        return randunit(rng)*(b-a) + a
    if dist == NORMAL:
        r = randunit(rng)
        return math.sqrt(-2*math.log(r)) * math.sin(2*PI*randunit(rng))*b + a
    if dist == LOGNORMAL:
        return math.exp(random_value(rng, NORMAL, 0, 1)*b + a)
    if dist == BERNOULLI:
        return 1.0 if a >= randunit(rng) else 0.0
    if dist == PARETO:
        if b <= 0:
            raise Throw(f"random_pareto(m={a:g}, k={b:g}): k must be greater than 1")
        return a*randunit(rng)**(-1/b)
    if dist == EXPONENTIAL:
        if a <= 0:
            raise Throw(f"random_exponential(l={a:g}): l must be greater than 0")
        return -math.log(randunit(rng))/a
    if dist == RAYLEIGH:
        return a*math.sqrt(-2*math.log(1-randunit(rng)))
    if dist == WEIBULL:
        if b <= 0:
            raise Throw(f"random_weibull(l={a:g}, k={b:g}): k must be greater than 0")
        return a * (-math.log(1-randunit(rng)))**(1/b)
    if dist == GAMMA:
        return _gamma(rng, a, b)
    if dist == BETA:
        x1 = _gamma(rng, a, 1)
        x2 = _gamma(rng, b, 1)
        return x1/(x1+x2)
    if dist == TRIANGLE:
        return (randunit(rng) + randunit(rng))*(b-a)/2 + a
    raise ValueError(dist)

def _gamma(rng:random.Random, alpha:float, beta:float) -> float:
    """`random_gamma()`"""
    na = math.floor(alpha)
    if abs(na-alpha) < 1e-8 and na < 12:
        prod = 1.0
        for _ in range(int(na)):
            prod *= randunit(rng)
        return -beta*math.log(prod)
    if na < 1:
        p = E/(alpha+E)
        while True:
            u = randunit(rng)
            v = randunit(rng)
            if u < p:
                x = math.exp((1/alpha)*math.log(v))
                q = math.exp(-x)
            else:
                x = 1 - math.log(v)
                q = math.exp((alpha-1)*math.log(x))
            if randunit(rng) < q:
                return beta*x
    sqrta = math.sqrt(2*alpha-1)
    while True:
        while True:
            y = math.tan(PI*randunit(rng))
            x = sqrta*y + alpha - 1
            if x > 0:
                break
        v = randunit(rng)
        if v <= (1+y*y)*math.exp((alpha-1)*math.log(x/(alpha-1)) - sqrta*y):
            return beta*x

def _record(obj:str, fail_time:int, rest_time:int, fail_length:int=0, rest_length:int=0) -> dict[str,Any]:
    """An event record (gridlabd `OBJEVENTDETAILS`)"""
    return {"obj": obj, "made": None, "fail_time": fail_time, "rest_time": rest_time,
        "fail_length": fail_length, "rest_length": rest_length, "in_fault": False,
        "implemented": -1, "customers": 0, "customers_sec": 0}

class Eventgen(ReliabilityClass): # pylint: disable=too-many-public-methods
    """Behavior of class `eventgen`"""

    NAME = "eventgen"
    PASSCONFIG = "PRETOPDOWN|POSTTOPDOWN|AUTOLOCK"
    TRL = TRL_DEMONSTRATED
    PROPERTIES = (
        ("target_group", "char1024", prop()),
        ("fault_type", "char256", prop()),
        ("failure_dist", "enumeration", prop(default="EXPONENTIAL", keywords=DISTRIBUTIONS)),
        ("restoration_dist", "enumeration", prop(default="PARETO", keywords=DISTRIBUTIONS)),
        ("failure_dist_param_1", "double", prop(default=repr(1.0/2592000.0))),
        ("failure_dist_param_2", "double", prop(default="0")),
        ("restoration_dist_param_1", "double", prop(default="1")),
        ("restoration_dist_param_2", "double", prop(default="1.00027785496")),
        ("manual_outages", "char1024", prop()),
        ("max_outage_length[s]", "double", prop(default="432000 s")),
        ("max_simultaneous_faults", "int32", prop(default="-1")),
        ("controlled_switch", "char256", prop("Name of a switch to manually fault/un-fault")),
        ("switch_state", "int32", prop("Current state (1=closed, 0=open) for the controlled switch", "1")),
        ("external_fault_event", "char1024", prop("This variable is populated from external programs with a fault they would like to add/remove to the system.")),
        ("use_external_faults", "bool", prop("Boolean to let the object know to check for faults messages from an external source.", "FALSE")),
    )
    EVENTS = ("init", "presync", "postsync")

    #
    # Initialization
    #
    @classmethod
    def init(cls, model:Any, name:str, t:int) -> bool: # pylint: disable=too-many-locals,too-many-branches,too-many-statements
        """`eventgen::create()` and `eventgen::init()`"""
        globs = model.globals
        mts = global_double(model, "minimum_timestep")
        off_nominal = mts > 1
        max_length = get_double(model, name, "max_outage_length")
        if off_nominal:
            gl_warning(f"eventgen:{name} - minimum_timestep set - all events at least 1 minimum step long")
            max_length = max(max_length, mts)
            if global_double(model, f"{MODULE}::maximum_event_length", "s") < mts:
                globs.set(f"{MODULE}::maximum_event_length", mts)
        if "DELTAMODE" in flags(model, name):
            if global_bool(model, f"{MODULE}::enable_subsecond_models"):
                raise Throw(f"eventgen:{name}: deltamode is not supported")
            gl_warning(f"Eventgen:{name} is flagged for deltamode, but reliability deltamode is not enabled")
        event_max = global_double(model, f"{MODULE}::maximum_event_length", "s")
        if max_length > event_max:
            max_length = event_max
            gl_warning(f"Maximum outage for {name} was above global max - restricted to global max")
        metrics = parent(model, name)
        if metrics is None:
            gl_warning(f"event_gen:{name} does not have a metrics object as a parent -- metrics are not calculated.")
        elif not isa(model, metrics, "metrics", MODULE):
            raise Throw(f"event_gen:{name} must be parented to a metrics object to properly function.")
        max_length = float(int(max_length))
        state = {
            "metrics": metrics, "mts": mts, "off_nominal": off_nominal, "max_length": int(max_length),
            "objs": [], "manual": False, "unhandled": [], "external": [], "next": 0,
            "faults": 0, "curr_int": 0, "curr_int_sec": 0, "diff_needed": False,
            "last_switch_state": 1, "dist": None, "clock": t,
            "rng": random.Random(int(globs.getvalue("randomseed") or 0)*1000003 + object_id(model, name)),
        }
        set_state(model, name, state)
        if not get_int(model, name, "use_external_faults"):
            if not get_text(model, name, "target_group"):
                cls._init_manual(model, name, state, t)
            else:
                cls._init_random(model, name, state)
        simult = get_int(model, name, "max_simultaneous_faults")
        if (simult == -1 or simult > 1) and metrics is not None:
            gl_warning(f"event_gen:{name} has the ability to generate more than 1 simultaneous fault - metrics may not be accurate")
        elif simult == 0 or simult < -1:
            raise Throw(f"event_gen:{name} must have a valid maximum simultaneous fault count number")
        return True

    @classmethod
    def _init_manual(cls, model:Any, name:str, state:dict[str,Any], start:int) -> None:
        """The manual list (`manual_outages`)"""
        state["manual"] = True
        text = get_text(model, name, "manual_outages")
        if not text:
            raise Throw(f"Manual event generation specified, but no events listed in event_gen:{name}")
        items = text.split(",")
        if len(items) % 3 != 0:
            raise Throw(f"event_gen:{name} has an invalid manual list")
        def timestamp(value:str) -> int:
            try:
                return to_timestamp(model, value)
            except CoreError as err:
                raise Throw(f"eventgen:{name}: manual outage time '{value}' is not valid") from err
        for index in range(0, len(items), 3):
            obj = items[index]
            if obj not in model.objects:
                raise Throw(f"eventgen:{name}: fault object {obj} was not found!")
            fail_time = timestamp(items[index+1])
            rest_time = timestamp(items[index+2])
            if fail_time < start:
                raise Throw(f"Manual event time in {name} must be AFTER the simulation start time")
            length = rest_time - fail_time
            if length > state["max_length"]:
                gl_warning(f"outage length for object:{obj} in eventgen:{name} exceeds the defined maximum outage.")
            if state["off_nominal"] and length < state["mts"]:
                length = int(state["mts"])
                rest_time = fail_time + length
                gl_warning(f"Outage length for object:{obj} is less than the minimum timestep of {state['mts']:.0f} seconds, rounded to minimum timestep")
            state["objs"].append(_record(obj, fail_time, rest_time, 0, length))

    @classmethod
    def _init_random(cls, model:Any, name:str, state:dict[str,Any]) -> None:
        """The objects of `target_group`, with their first times"""
        group = get_text(model, name, "target_group")
        try:
            objs = find(model, group)
        except FindError:
            objs = []
        if not objs:
            raise Throw(f"Failure to find devices for {name} specified as: {group}")
        for obj in objs:
            record = _record(obj, 0, TS_NEVER)
            cls._draw(model, name, state, record)
            state["objs"].append(record)
        state["dist"] = cls._distributions(model, name)

    #
    # Random times
    #
    @staticmethod
    def _distributions(model:Any, name:str) -> tuple[int,float,float,int,float,float]:
        """The distributions and their parameters"""
        return (get_int(model, name, "failure_dist"), get_double(model, name, "failure_dist_param_1"),
            get_double(model, name, "failure_dist_param_2"), get_int(model, name, "restoration_dist"),
            get_double(model, name, "restoration_dist_param_1"), get_double(model, name, "restoration_dist_param_2"))

    @classmethod
    def gen_random_time(cls, model:Any, name:str, dist:int, param_1:float, param_2:float) -> int:
        """`eventgen::gen_random_time()`: a random time in whole seconds, at
        least one minimum time step"""
        state = get_state(model, name)
        if dist not in _DIST_NAMES:
            raise Throw(f"Undefined distribution in eventgen {name}")
        value = random_value(state["rng"], dist, param_1, param_2)
        if state["off_nominal"] and value < state["mts"]:
            value = state["mts"]
            gl_warning(f"Outage length is less than the minimum timestep of {state['mts']:.0f} seconds, rounded to minimum timestep")
        return int(value)

    @classmethod
    def _draw(cls, model:Any, name:str, state:dict[str,Any], record:dict[str,Any], restoration:bool=True) -> None:
        """New time to failure (and to restoration) of a random object"""
        fdist, fp1, fp2, rdist, rp1, rp2 = cls._distributions(model, name)
        record["fail_length"] = cls.gen_random_time(model, name, fdist, fp1, fp2)
        if restoration:
            length = cls.gen_random_time(model, name, rdist, rp1, rp2)
            record["rest_length"] = min(length, state["max_length"])

    #
    # Synchronization
    #
    @classmethod
    def presync(cls, model:Any, name:str, t:int) -> int: # pylint: disable=too-many-branches
        """`eventgen::presync()`: induces and restores the events due;
        returns the next event time as a soft event"""
        state = get_state(model, name)
        state["curr_int"] = state["curr_int_sec"] = 0
        state["diff_needed"] = False
        if not get_int(model, name, "use_external_faults"):
            switch = get_text(model, name, "controlled_switch")
            if switch:
                switch_state = get_int(model, name, "switch_state")
                if switch_state != state["last_switch_state"]:
                    t0 = state["clock"]
                    gl_output(f"Switch {switch} changing status to {switch_state} at {t0} going to {t}")
                    if switch not in model.objects:
                        raise Throw(f"eventgen:{name}: controlled switch {switch} was not found")
                    if switch_state == 1:
                        cls.add_event(model, name, switch, "SW-ABC", t0 - 50, 50, 24, True)
                    else:
                        cls.add_event(model, name, switch, "SW-ABC", t0, TS_NEVER, -1, False)
                    state["last_switch_state"] = switch_state
            if state["next"] == 0:
                state["next"] = TS_NEVER
                for record in state["objs"]:
                    if not state["manual"]:
                        record["fail_time"] = t + record["fail_length"]
                    state["next"] = min(state["next"], record["fail_time"])
            cls.regen_events(model, name, t)
        else:
            text = get_text(model, name, "external_fault_event")
            if text:
                cls.parse_external_fault_events(model, name, text)
                set_text(model, name, "external_fault_event", "")
            cls._external(model, name, state)
        if t >= state["next"]:
            cls.do_event(model, name, t)
        return TS_NEVER if state["next"] == TS_NEVER else -state["next"]

    @classmethod
    def postsync(cls, model:Any, name:str, t:int) -> int:
        """`eventgen::postsync()`: the customer counts of the events
        induced at this time step"""
        state = get_state(model, name)
        metrics = state["metrics"]
        if state["diff_needed"] and metrics is not None:
            secondary = Metrics.secondary(model, metrics)
            after, after_sec = Metrics.interrupted_count(model, metrics)
            diff = after - state["curr_int"]
            if diff < 0:
                gl_warning("Afflicted object count went negative - using after fault count")
                diff = after
            diff_sec = after_sec - state["curr_int_sec"]
            if secondary and diff_sec < 0:
                gl_warning("Afflicted secondary object count went negative - using after fault count")
                diff_sec = after_sec
            for record in state["objs"] + state["unhandled"]:
                if record["customers"] == -1:
                    record["customers"] = diff
                if secondary and record["customers_sec"] == -1:
                    record["customers_sec"] = diff_sec
        state["clock"] = t
        return TS_NEVER

    @classmethod
    def regen_events(cls, model:Any, name:str, t:int) -> None:
        """`eventgen::regen_events()`: new times when the distributions or
        their parameters changed"""
        state = get_state(model, name)
        if state["manual"]:
            return
        current = cls._distributions(model, name)
        if current == state["dist"]:
            return
        state["dist"] = current
        gl_verbose(f"Distribution parameters changed for {name}")
        state["next"] = TS_NEVER
        for record in state["objs"]:
            if not record["in_fault"]:
                cls._draw(model, name, state, record)
                record["fail_time"] = t + record["fail_length"]
                state["next"] = min(state["next"], record["fail_time"])
                record["rest_time"] = TS_NEVER
                record["in_fault"] = False
            else:
                state["next"] = min(state["next"], record["rest_time"])

    @staticmethod
    def _count_before(model:Any, state:dict[str,Any]) -> None:
        """Counts the interrupted customers before the first fault of the
        time step"""
        if not state["diff_needed"] and state["metrics"] is not None:
            state["curr_int"], state["curr_int_sec"] = Metrics.interrupted_count(model, state["metrics"])
            state["diff_needed"] = True

    @classmethod
    def _extra(cls, model:Any, state:dict[str,Any]) -> Any:
        return None if state["metrics"] is None else Metrics.extra_data(model, state["metrics"])

    @classmethod
    def _create(cls, model:Any, state:dict[str,Any], record:dict[str,Any], fault_type:str, missing:str, failed:str) -> int: # pylint: disable=too-many-arguments,too-many-positional-arguments
        """Induces a fault (`create_fault`); returns the repair time"""
        obj = record["obj"]
        call = function(model, obj, "create_fault")
        if call is None:
            raise Throw(missing)
        result, made, implemented, repair = call(model, obj, fault_type, record["implemented"], cls._extra(model, state))
        if result == 0:
            raise Throw(failed)
        record["made"] = made
        record["implemented"] = implemented
        return int(repair or 0)

    @classmethod
    def _fix(cls, model:Any, name:str, state:dict[str,Any], record:dict[str,Any], fault_type:str) -> None:
        """Restores an object (`fix_fault`) and reports the event"""
        obj = record["obj"]
        call = function(model, obj, "fix_fault")
        if call is None:
            raise Throw(f"Unable to induce event on {obj}")
        result, implemented, fault_name = call(model, obj, record["implemented"], cls._extra(model, state))
        if result == 0:
            raise Throw(f"Failed to induce repair on {obj}")
        record["implemented"] = implemented
        if state["metrics"] is not None:
            Metrics.event_ended(model, state["metrics"], name, obj, record["made"], record["fail_time"],
                record["rest_time"], fault_type, fault_name, record["customers"], record["customers_sec"])

    @classmethod
    def do_event(cls, model:Any, name:str, t:int) -> None: # pylint: disable=too-many-branches,too-many-statements
        """`eventgen::do_event()`: induces and restores the events due and
        finds the next event time"""
        state = get_state(model, name)
        fault_type = get_text(model, name, "fault_type")
        simult = get_int(model, name, "max_simultaneous_faults")
        state["next"] = TS_NEVER
        for index, record in enumerate(state["objs"]):
            obj = record["obj"]
            if record["fail_time"] <= t and not record["in_fault"]:
                if state["faults"] < simult or simult == -1:
                    cls._count_before(model, state)
                    repair = cls._create(model, state, record, fault_type,
                        f"Unable to induce event on {obj} (function 'create_fault' not implemented)",
                        f"Failed to induce event on {obj} (function 'create_fault' returned 0)")
                    if not state["manual"]:
                        record["rest_time"] = t + record["rest_length"]
                    if repair != 0:
                        record["rest_time"] += repair
                    state["next"] = min(state["next"], record["rest_time"])
                    record["in_fault"] = True
                    record["customers"] = record["customers_sec"] = -1
                    state["faults"] += 1
                elif not state["manual"]:
                    cls._draw(model, name, state, record, restoration=False)
                    record["fail_time"] = t + record["fail_length"]
                    state["next"] = min(state["next"], record["fail_time"])
                else:
                    gl_warning(f"Manual event {index} of eventgen:{name} exceeded the simultaneous fault limit and was ignored")
                    record["rest_time"] = record["fail_time"] = TS_NEVER
            elif record["rest_time"] <= t:
                cls._fix(model, name, state, record, fault_type)
                if not state["manual"]:
                    cls._draw(model, name, state, record)
                    record["fail_time"] = t + record["fail_length"]
                    state["next"] = min(state["next"], record["fail_time"])
                    record["rest_time"] = TS_NEVER
                else:
                    record["fail_time"] = record["rest_time"] = TS_NEVER
                record["in_fault"] = False
                state["faults"] -= 1
            elif not record["in_fault"]:
                state["next"] = min(state["next"], record["fail_time"])
            else:
                state["next"] = min(state["next"], record["rest_time"])
        kept = []
        for record in state["unhandled"]:
            obj = record["obj"]
            if record["fail_time"] <= t and not record["in_fault"]:
                cls._count_before(model, state)
                repair = cls._create(model, state, record, record["event_type"],
                    f"Unable to induce event on {obj}", f"Failed to induce event on {obj}")
                if repair != 0 and record["rest_time"] != TS_NEVER:
                    record["rest_time"] += repair
                state["next"] = min(state["next"], record["rest_time"])
                record["in_fault"] = True
                record["customers"] = record["customers_sec"] = -1
                state["faults"] += 1
                if record["rest_time"] == TS_NEVER:
                    continue
            elif record["rest_time"] <= t:
                cls._fix(model, name, state, record, record["event_type"])
                state["faults"] -= 1
                continue
            elif not record["in_fault"]:
                state["next"] = min(state["next"], record["fail_time"])
            else:
                state["next"] = min(state["next"], record["rest_time"])
            kept.append(record)
        state["unhandled"] = kept
        state["faults"] = sum(1 for x in state["objs"] + state["unhandled"] if x["in_fault"])

    #
    # Events from other objects and external programs
    #
    @classmethod
    def add_event(cls, model:Any, name:str, obj_to_fault:str, event_type:str, fail_time:int, # pylint: disable=too-many-arguments,too-many-positional-arguments
            rest_length:int, implemented_fault:int, fault_state:bool) -> int:
        """`add_event()` (`eventgen::add_unhandled_event()`): adds an event
        on `obj_to_fault` of type `event_type`, faulted at `fail_time` for
        `rest_length` seconds (`TS_NEVER` and not `fault_state`: never
        restored), already faulted with `implemented_fault` when
        `fault_state`; returns 1"""
        state = get_state(model, name)
        if state["off_nominal"] and rest_length < state["mts"]:
            rest_length = int(state["mts"])
            gl_warning(f"Outage length for object:{obj_to_fault} is less than the minimum timestep of {state['mts']:.0f} seconds, rounded to minimum timestep")
        if not fault_state and rest_length == TS_NEVER:
            rest_time = TS_NEVER
        else:
            rest_time = fail_time + rest_length
        record = _record(obj_to_fault, fail_time, rest_time, TS_NEVER, rest_length)
        record["implemented"] = implemented_fault if fault_state else -1
        record["in_fault"] = bool(fault_state)
        record["event_type"] = str(event_type)[:32]
        state["unhandled"].insert(0, record)
        state["next"] = min(state["next"], rest_time if fault_state else fail_time)
        return 1

    @classmethod
    def parse_external_fault_events(cls, model:Any, name:str, text:str) -> None: # pylint: disable=unused-argument
        """`eventgen::parse_external_fault_events()`"""
        state = get_state(model, name)
        try:
            events = json.loads(text)
        except ValueError as err:
            raise Throw(f"eventgent::parse_external_fault_events():Json parse failed to parse string = {text}") from err
        values = events.values() if isinstance(events, dict) else events if isinstance(events, list) else []
        for event in values:
            event_name = str(event.get("name", ""))
            known = next((x for x in state["external"] if x["name"] == event_name), None)
            if known is not None:
                known["disable"] = True
                continue
            obj = str(event.get("fault_object", ""))
            if obj not in model.objects:
                gl_warning(f"eventgen::parse_external_fault_event: no object with name {obj} was found. Ignoring fault event.")
                continue
            state["external"].append({"name": event_name, "type": str(event.get("type", "")), "obj": obj,
                "made": None, "enable": True, "enabled": False, "disable": False, "implemented": 0})

    @classmethod
    def _external(cls, model:Any, name:str, state:dict[str,Any]) -> None: # pylint: disable=unused-argument
        """Induces and clears the external events"""
        kept = []
        for event in state["external"]:
            obj = event["obj"]
            if event["enable"] and not event["enabled"]:
                call = function(model, obj, "create_fault")
                if call is None:
                    raise Throw(f"Unable to induce event on {obj}")
                _, event["made"], event["implemented"], _ = call(model, obj, event["type"], event["implemented"], None)
                event["enabled"] = True
            elif event["disable"] and event["enabled"]:
                call = function(model, obj, "clear_fault")
                if call is None:
                    raise Throw(f"Unable to induce event on {obj}")
                result, event["implemented"], _ = call(model, obj, event["implemented"])
                event["enabled"] = False
                if result == 0:
                    raise Throw(f"Failed to induce repair on {obj}")
            if not (event["disable"] and not event["enabled"]):
                kept.append(event)
        state["external"] = kept

__all__ = ["Eventgen"]
