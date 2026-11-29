# pylint: disable=line-too-long
# (the markdown tables in the docstring are kept one row per line)
"""Outage cost (class `cost`)

A `cost` object, a child of a `triplex_meter`, adds up the end-user costs
of the outages its meter's customer sees, by cost type, from the costs of
Burlingame and Walton (2013), Table 4.

Syntax
------

    module powerflow;
    module reliability;
    object triplex_meter {
        ...
        object cost {
            type "FOOD|WATER|SEPTIC|GEN_BASIC|GEN_COMFORT|GEN_ALL|LODGING|BUSINESS|ELDERCARE|HEATING|COOKING|LIGHTS|WAGES";
        };
    }

Properties
----------

| Property | Type | Default | Description |
| -------- | ---- | ------- | ----------- |
| `total` | `double[$]` | `0 $` | Total cost of outages (output) |
| `type` | `set` | the global `default_cost_type` | Type of costs incurred during outages |

Globals
-------

The class creates the global `default_cost_type` (gridlabd creates it
without the module prefix), the cost types of objects that do not set
`type` (default `FOOD|HEATING|COOKING|LIGHTS`), and, for each cost type
`X`, the globals `reliability::X_delay_time[h]`,
`reliability::X_fixed_cost[$]`, and `reliability::X_variable_cost[$/h]`
(the unit in brackets is part of gridlabd's global name; the values are
unitless doubles):

| Type | Delay (h) | Fixed ($) | Variable ($/h) |
| ---- | --------: | --------: | -------------: |
| `FOOD` | 8 | 72 | 0 |
| `WATER` | 1 | 0 | 6.25 |
| `SEPTIC` | 24 | 1492 | 0 |
| `GEN_BASIC` | 0 | 4000 | 39 |
| `GEN_COMFORT` | 0 | 4000 | 83 |
| `GEN_ALL` | 0 | 8000 | 222 |
| `LODGING` | 48 | 0 | 12.5 |
| `BUSINESS` | 72 | 0 | 10 |
| `ELDERCARE` | 24 | 0 | 12.5 |
| `HEATING` | 1 | 100 | 2 |
| `COOKING` | 12 | 100 | 1.5 |
| `LIGHTS` | 0 | 100 | 1.5 |
| `WAGES` | 48 | 0 | 12 |

Description
-----------

A `cost` object is expected to satisfy:

1. At initialization it fails (`init_cost(obj=ID;NAME): parent is not a
   triplex_meter object`) unless its parent is a powerflow
   `triplex_meter`; an object that does not set `type` takes the value of
   `default_cost_type`.
2. At each commit, when the parent's `customer_interrupted` is true and
   no outage is in progress, an outage starts at that time; when it is
   false and an outage is in progress, the outage ends, and for each cost
   type of `type` whose delay is shorter than the outage's duration `d`
   (hours), `total` grows by the fixed cost plus the variable cost times
   `d` less the delay.
3. The globals are read when an outage ends, so changes to them take
   effect for the outages that end after the change.

Examples
--------

The parent's `customer_interrupted` would be set by the powerflow
solution; here a player writes it (`module tape;`, `arras-tape`):

    >>> from arras import Model, Class, Runner
    >>> Class.reset()
    >>> with open("outage.csv", "w") as fh:
    ...     _ = fh.write("2020-01-01 01:00:00,TRUE\\n2020-01-01 11:00:00,FALSE\\n")
    >>> m = Model()
    >>> m.read_glm('''clock { timezone "UTC"; starttime "2020-01-01 00:00:00"; stoptime "2020-01-02 00:00:00"; }
    ... module powerflow;
    ... module reliability;
    ... module tape;
    ... object triplex_meter { name "m"; phases AS; nominal_voltage 120; bustype SWING;
    ...     object player { file "outage.csv"; property "customer_interrupted"; }; }
    ... object cost { name "c"; parent "m"; type "FOOD|LIGHTS"; }
    ... ''')
    >>> Runner(model=m).returncode
    0
    >>> m.get_property("c", "total") # FOOD 72 + 0, LIGHTS 100 + 1.5 * 10
    '187.0'
    >>> Class.reset()

Caveats
-------

- The object gets its behavior from class event handlers, so it works only
  in `arras.runner.Runner` simulations.
- The powerflow meters do not compute `customer_interrupted` yet (faults
  are not ported in `arras-powerflow`), so the outages must be written to
  it, by a player for example.

Differences from gridlabd (as of gridlabd master 076e78a, 2026-08-16)
-----------------------------------------------------------------

None.

References
----------

- `arras-energy/gridlabd`: `module/reliability/cost.cpp`, `cost.h`
- M. Burlingame and P. Walton, *NARUC and MDPSC cost-benefit analysis of
  various electric reliability improvement projects from the end users'
  perspective*, November 15, 2013, Table 4 (page 21)
"""

from typing import Any

from ._base import ReliabilityClass, prop, keywords
from ._common import (MODULE, TRL_PROTOTYPE, TS_NEVER, Throw, get_state, set_state, get_int,
    get_double, set_double, parent, isa, property_type, global_double)

COSTS = (
    # name, type, delay (h), fixed ($), variable ($/h)
    ("FOOD", 0x0001, 8.0, 72.00, 0.00),
    ("WATER", 0x0002, 1.0, 0.00, 6.25),
    ("SEPTIC", 0x0004, 24.0, 1492.00, 0.00),
    ("GEN_BASIC", 0x0008, 0.0, 4000.00, 39.00),
    ("GEN_COMFORT", 0x0010, 0.0, 4000.00, 83.00),
    ("GEN_ALL", 0x0020, 0.0, 8000.00, 222.00),
    ("LODGING", 0x0040, 48.0, 0.00, 12.50),
    ("BUSINESS", 0x0080, 72.0, 0.00, 10.00),
    ("ELDERCARE", 0x0100, 24.0, 0.00, 12.50),
    ("HEATING", 0x0200, 1.0, 100.00, 2.00),
    ("COOKING", 0x0400, 12.0, 100.00, 1.50),
    ("LIGHTS", 0x0800, 0.0, 100.00, 1.50),
    ("WAGES", 0x1000, 48.0, 0.00, 12.00),
)
"""Cost data (gridlabd `cost_data[]`): name, type bit, delay (h), fixed
cost ($), variable cost ($/h)"""

COST_TYPES = keywords(*(x[0] for x in COSTS), values=tuple(x[1] for x in COSTS))
"""Keywords of `type` and `default_cost_type`"""

DEFAULT_COST_TYPE = "FOOD|HEATING|COOKING|LIGHTS"
"""Initial value of the global `default_cost_type`"""

def cost_globals() -> list[tuple[str,Any,str,dict[str,Any]]]:
    """Globals the class creates, in gridlabd's order: name, value, type,
    and `Globals.create()` options"""
    result: list[tuple[str,Any,str,dict[str,Any]]] = [("default_cost_type", DEFAULT_COST_TYPE, "set",
        {"keywords": COST_TYPES, "description": "Default cost types to include in total cost"})]
    for name, _, delay, fixed, variable in COSTS:
        result.append((f"{MODULE}::{name}_delay_time[h]", delay, "double", {"description": f"Value for '{name}' delay time (h)"}))
        result.append((f"{MODULE}::{name}_fixed_cost[$]", fixed, "double", {"description": f"Value for '{name}' fixed cost ($)"}))
        result.append((f"{MODULE}::{name}_variable_cost[$/h]", variable, "double", {"description": f"Value for '{name}' variable cost ($/h)"}))
    return result

class Cost(ReliabilityClass):
    """Behavior of class `cost`"""

    NAME = "cost"
    PASSCONFIG = "AUTOLOCK"
    TRL = TRL_PROTOTYPE
    PROPERTIES = (
        ("total[$]", "double", prop("Total cost of outages", "0 $", flags="OUTPUT")),
        ("type", "set", prop("Type of costs incurred during outages", DEFAULT_COST_TYPE, keywords=COST_TYPES)),
    )
    EVENTS = ("init", "commit")

    @classmethod
    def init(cls, model:Any, name:str, t:int) -> bool: # pylint: disable=unused-argument
        """`cost::create()` and `cost::init()`: the default cost types and
        the parent meter"""
        obj = model.objects[name]
        if "type" not in obj:
            model.set_property(name, "type", model.globals.get("default_cost_type"))
        meter = parent(model, name)
        if not isa(model, meter, "triplex_meter", "powerflow"):
            raise Throw("parent is not a triplex_meter object")
        if property_type(model, meter, "customer_interrupted") != "bool":
            raise Throw("parent does not publish meter status (customer_interrupted)")
        set_state(model, name, {"meter": meter, "interrupted_at": TS_NEVER})
        return True

    @classmethod
    def commit(cls, model:Any, name:str, t:int) -> int:
        """`cost::commit()`: starts and ends outages, adding the costs of
        each ended outage to `total`"""
        state = get_state(model, name)
        interrupted = bool(get_int(model, state["meter"], "customer_interrupted"))
        if interrupted and state["interrupted_at"] == TS_NEVER:
            state["interrupted_at"] = t
        elif not interrupted and state["interrupted_at"] != TS_NEVER:
            duration = (t - state["interrupted_at"]) / 3600.0
            types = get_int(model, name, "type")
            total = get_double(model, name, "total")
            for cname, bit, _, _, _ in COSTS:
                delay = global_double(model, f"{MODULE}::{cname}_delay_time[h]")
                if duration > delay and types & bit == bit:
                    fixed = global_double(model, f"{MODULE}::{cname}_fixed_cost[$]")
                    variable = global_double(model, f"{MODULE}::{cname}_variable_cost[$/h]")
                    total += fixed + variable * (duration - delay)
            set_double(model, name, "total", total)
            state["interrupted_at"] = TS_NEVER
        return TS_NEVER

__all__ = ["Cost"]
