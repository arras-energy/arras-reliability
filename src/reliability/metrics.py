# pylint: disable=line-too-long
# (the markdown tables in the docstring are kept one row per line)
"""Reliability metrics (class `metrics`)

A `metrics` object counts the interrupted customers of a group of objects,
has a module metrics object (a powerflow `power_metrics`) compute the
reliability indices of the events its `eventgen` children report, and
writes them, with an event log, to a report file.

Syntax
------

    module reliability {
        report_event_log {TRUE,FALSE};          // default TRUE
    }
    object metrics {
        report_file "<file>";
        customer_group "<find expression>";     // e.g. "groupid=METERS"
        module_metrics_object <power_metrics>;
        metrics_of_interest "<metric>[,<metric>...]";  // e.g. "SAIFI,SAIDI,CAIDI,ASAI,MAIFI"
        metric_interval <seconds>;              // default 0: no interval metrics
        report_interval <seconds>;              // default 31536000 (a year)
    }

Properties
----------

| Property | Type | Default | Description |
| -------- | ---- | ------- | ----------- |
| `report_file` | `char1024` | | the file the report is written to |
| `customer_group` | `char1024` | | find expression of the customer objects |
| `module_metrics_object` | `object` | | the object that computes the indices |
| `metrics_of_interest` | `char1024` | | comma-separated names of the indices reported |
| `metric_interval` | `double[s]` | `0 s` | interval of the interval indices (0: none) |
| `report_interval` | `double[s]` | `31536000 s` | interval of the report lines |

Description
-----------

A `metrics` object is expected to satisfy:

1. At initialization it fails (`init_metrics(obj=ID;NAME): MESSAGE`,
   with gridlabd's messages) when `module_metrics_object` is not set or
   does not publish `init_reliability` (which must return a value),
   `reset_interval_metrics`, `reset_annual_metrics`, and `calc_metrics`;
   when `metrics_of_interest` is empty or names a property that is not a
   `double` of the module metrics object; when `report_file` is empty or
   cannot be written; and when `customer_group` finds no object or an
   object that does not publish the `bool` `customer_interrupted`. The
   interval index of each metric (`NAME_int`) is reported when the module
   metrics object publishes it as a `double`.
2. The customers are the objects `customer_group` finds, in creation
   order. When the first publishes the `bool`
   `customer_interrupted_secondary`, every customer must publish it, and
   secondary (momentary) interruptions are counted; otherwise it warns
   `Unable to find secondary interruption flag, no secondary
   interruptions recorded in metrics:NAME`.
3. At initialization it calls the interval and annual resets of the module
   metrics object, then writes `report_file` anew: `Reliability report
   for MODELNAME`, `Number of customers = N`, a blank line, then the text
   the module metrics object's `logfile_extra` returns, if it publishes
   one.
4. At its first postsync pass it schedules the next metric interval
   (none when `metric_interval` is 0), report, and annual (365 days)
   times from that time, and, with `reliability::report_event_log`,
   appends the event log header (`Events for year starting at ...` and
   the CSV column names, with the secondary column when secondary
   interruptions are counted).
5. Once per time step, in its postsync pass, with `t0` the time of its
   previous postsync pass (gridlabd's object clock, which its postsync
   pass sets): when `t0` reaches the report time
   it appends the indices (`NAME = %f, ...` and, with a metric interval,
   `Interval values: NAME = %f, ...`); when it reaches the metric
   interval time it appends them (unless just written), resets the
   interval indices, restarts the interval event count, and, with the
   event log and an interval other than a year, appends `New Metric
   Interval started at ...`; when it reaches the annual time it appends
   the indices (unless written at this step), resets the annual indices,
   restarts the annual event count, and, with the event log, appends `New
   Annual Interval started at ...`. Each next time is `t0` plus its
   interval. It returns the earliest of the next times as a soft event.
6. When an `eventgen` child ends an event, `event_ended()` has the module
   metrics object compute the indices (`calc_metrics` with the number of
   customers interrupted, and secondarily interrupted, the number of
   customers, the event's duration, and `metric_interval`), counts the
   event, and, with the event log, appends its line: annual and interval
   event numbers, start and end times, the faulted object's class and
   name, the `eventgen`'s name, the protective device's name (`N/A` when
   none), the desired and implemented fault types, and the customer
   counts.

Examples
--------

With a powerflow `power_metrics` object (which needs a `fault_check`
object, so a minimal network) and two customer meters:

    >>> from arras import Model, Class, Runner
    >>> Class.reset()
    >>> m = Model()
    >>> m.read_glm('''clock { timezone "UTC"; starttime "2020-01-01 00:00:00"; stoptime "2020-01-01 00:00:00"; }
    ... module powerflow { solver_method NR; }
    ... module reliability;
    ... object node { name "n"; phases ABCN; nominal_voltage 7200; bustype SWING; }
    ... object fault_check { name "fc"; }
    ... object power_metrics { name "pm"; base_time_value 1 h; }
    ... object meter { name "m1"; parent "n"; phases ABCN; nominal_voltage 7200; groupid "CUSTOMERS"; }
    ... object meter { name "m2"; parent "n"; phases ABCN; nominal_voltage 7200; groupid "CUSTOMERS"; }
    ... object metrics { name "rm"; report_file "report.txt"; module_metrics_object "pm";
    ...     metrics_of_interest "SAIFI,SAIDI"; customer_group "groupid=CUSTOMERS"; }
    ... ''')
    >>> Runner(model=m).returncode
    0
    >>> for line in open("report.txt"):
    ...     print(line.rstrip())
    Reliability report for
    Number of customers = 2
    <BLANKLINE>
    1366 metrics based around 1-hour base (outage-hours)
    <BLANKLINE>
    Events for year starting at 2020-01-01 00:00:00
    Annual Event #,Metric Interval Event #,Starting DateTime (YYYY-MM-DD hh:mm:ss),Ending DateTime (YYYY-MM-DD hh:mm:ss),Object type,Object Name,Inducing Object,"Protective" Device,Desired Fault type,Implemented Fault Type,Number customers affected,Secondary number of customers affected
    >>> Class.reset()

Caveats
-------

- The object gets its behavior from class event handlers, so it works only
  in `arras.runner.Runner` simulations.
- The powerflow meters do not compute `customer_interrupted` yet (faults
  are not ported in `arras-powerflow`), so the customer counts are those
  written to the meters.

Differences from gridlabd (as of gridlabd master 076e78a, 2026-08-16)
-----------------------------------------------------------------

1. Without secondary interruptions, `calc_metrics` is called with 0
   secondary interruptions; gridlabd's `event_ended()` calls the
   seven-argument function with six arguments, so the customer count is
   passed as the secondary count and the duration as the customer count.
2. The module metrics object's functions are classmethods of its behavior
   class taking the model and the object's name (`calc_metrics(model, name,
   number_int, number_int_secondary, total_customers, rest_time,
   base_time)`, `reset_interval_metrics(model, name)`,
   `reset_annual_metrics(model, name)`, `init_reliability(model, name,
   caller)`, `logfile_extra(model, name)`, which returns the text), as
   `arras-powerflow`'s `power_metrics` publishes them.
3. A `customer_group` that is not a valid find expression fails with the
   message of an expression that finds nothing (`Failure to find devices
   for NAME specified as: GROUP`); `arras` finds objects by header values
   only (`arras._find`).

References
----------

- `arras-energy/gridlabd`: `module/reliability/metrics.cpp`, `metrics.h`,
  `module/powerflow/power_metrics.cpp`
- [Metrics](https://docs.gridlabd.us/index.html?owner=arras-energy&project=gridlabd&doc=/Module/Reliability/Metrics.md)
  (`docs/Module/Reliability/Metrics.md`)
- IEEE Std 1366-2003, *IEEE Guide for Electric Power Distribution
  Reliability Indices*
"""

from typing import Any

from arras._find import find, FindError

from ._base import ReliabilityClass, prop
from ._common import (MODULE, TRL_DEMONSTRATED, TS_NEVER, YEAR, Throw, get_state, set_state,
    get_double, get_int, get_text, gl_warning, ref, function, property_type, timestring, global_bool)

LOG_HEADER = "Annual Event #,Metric Interval Event #,Starting DateTime (YYYY-MM-DD hh:mm:ss),Ending DateTime (YYYY-MM-DD hh:mm:ss),Object type,Object Name,Inducing Object,\"Protective\" Device,Desired Fault type,Implemented Fault Type,Number customers affected"
"""Columns of the event log"""

def _append(file:str, text:str) -> None:
    with open(file, "a", encoding="utf-8") as fh:
        fh.write(text)

class Metrics(ReliabilityClass):
    """Behavior of class `metrics`"""

    NAME = "metrics"
    PASSCONFIG = "POSTTOPDOWN|AUTOLOCK"
    TRL = TRL_DEMONSTRATED
    PROPERTIES = (
        ("report_file", "char1024", prop()),
        ("customer_group", "char1024", prop()),
        ("module_metrics_object", "object", prop()),
        ("metrics_of_interest", "char1024", prop()),
        ("metric_interval[s]", "double", prop(default="0 s")),
        ("report_interval[s]", "double", prop(default="31536000 s")),
    )
    EVENTS = ("init", "postsync")

    @classmethod
    def init(cls, model:Any, name:str, t:int) -> bool: # pylint: disable=too-many-locals,too-many-branches,too-many-statements
        """`metrics::init()`: maps the module metrics object's functions
        and indices, finds the customers, and starts the report file"""
        mmo = ref(model, name, "module_metrics_object")
        if mmo is None:
            raise Throw(f"Please specify a module metrics object for metrics:{name}")
        init_reliability = function(model, mmo, "init_reliability")
        if init_reliability is None:
            raise Throw(f"Unable to map reliability init function on {mmo} in {name}")
        extra = init_reliability(model, mmo, name)
        if extra is None:
            raise Throw(f"Unable to map reliability init function on {mmo} in {name}")
        text = get_text(model, name, "metrics_of_interest")
        if len(text) >= 1024:
            raise Throw(f"Maximum length exceeded on metrics_of_interest in metrics:{name}")
        names = text.split(",") if text else []
        if not names or (len(names) == 1 and len(text) <= 1):
            raise Throw(f"No indices of interest specified for metrics:{name}")
        indices = []
        for metric in names:
            if property_type(model, mmo, metric) != "double":
                raise Throw(f"Unable to find metric {metric} in object {mmo} for metric:{name}")
            interval = f"{metric}_int" if property_type(model, mmo, f"{metric}_int") == "double" else None
            indices.append((metric, interval))
        calls = {}
        for fname, what in (("reset_interval_metrics", "interval reset"), ("reset_annual_metrics", "annual reset"),
                ("calc_metrics", "metric computation function")):
            calls[fname] = function(model, mmo, fname)
            if calls[fname] is None:
                raise Throw(f"Failed to map {what} in metrics object {mmo} for metrics:{name}")
        if calls["reset_interval_metrics"](model, mmo) != 1:
            raise Throw(f"Failed to reset interval metrics for {mmo} by metrics:{name}")
        if calls["reset_annual_metrics"](model, mmo) != 1:
            raise Throw(f"Failed to reset annual metrics for {mmo} by metrics:{name}")
        metric_interval = int(get_double(model, name, "metric_interval"))
        report_interval = int(get_double(model, name, "report_interval"))
        report_file = get_text(model, name, "report_file")
        if not report_file:
            raise Throw(f"Please specify a proper report file name if you would like an output file from metrics:{name}")
        try:
            fh = open(report_file, "w", encoding="utf-8") # pylint: disable=consider-using-with
        except OSError as err:
            raise Throw(f"Unable to create the report file '{report_file}' for metrics:{name}") from err
        with fh:
            fh.write(f"Reliability report for {model.globals.getvalue('modelname') or ''}\n")
            group = get_text(model, name, "customer_group")
            try:
                customers = find(model, group)
            except FindError:
                customers = []
            if not customers:
                raise Throw(f"Failure to find devices for {name} specified as: {group}")
            secondary = False
            for index, customer in enumerate(customers):
                if property_type(model, customer, "customer_interrupted") != "bool":
                    raise Throw(f"Unable to find interrupted flag for customer object {customer} in metrics:{name}")
                has_secondary = property_type(model, customer, "customer_interrupted_secondary") == "bool"
                if index == 0:
                    if has_secondary:
                        secondary = True
                    else:
                        gl_warning(f"Unable to find secondary interruption flag, no secondary interruptions recorded in metrics:{name}")
                elif secondary and not has_secondary:
                    raise Throw(f"Unable to find secondary interruption flag for customer object {customer} in metrics:{name}")
            fh.write(f"Number of customers = {len(customers)}\n\n")
            logfile_extra = function(model, mmo, "logfile_extra")
            if logfile_extra is not None:
                extra_text = logfile_extra(model, mmo)
                if not extra_text:
                    raise Throw(f"Failed to write extra header material for {mmo} in {name}")
                fh.write(extra_text)
        set_state(model, name, {
            "mmo": mmo, "extra": extra, "indices": indices, "calls": calls,
            "metric_interval": metric_interval, "report_interval": report_interval,
            "metric_equal_annual": metric_interval == YEAR, "report_file": report_file,
            "customers": customers, "secondary": secondary, "curr_time": TS_NEVER, "clock": t,
            "next_metric": 0, "next_report": 0, "next_annual": 0,
            "metric_count": 0, "annual_count": 0,
        })
        return True

    @staticmethod
    def report_event_log(model:Any) -> bool:
        """`reliability::report_event_log`"""
        return global_bool(model, f"{MODULE}::report_event_log")

    @classmethod
    def postsync(cls, model:Any, name:str, t:int) -> int: # pylint: disable=too-many-branches
        """`metrics::postsync()`: the report lines and the interval and
        annual resets; returns the next of their times as a soft event"""
        state = get_state(model, name)
        t0 = state["clock"]
        log = cls.report_event_log(model)
        if state["curr_time"] == TS_NEVER:
            state["next_metric"] = TS_NEVER if state["metric_interval"] == 0 else t + state["metric_interval"]
            state["next_report"] = t + state["report_interval"]
            state["next_annual"] = t + YEAR
            if log:
                header = LOG_HEADER + (",Secondary number of customers affected" if state["secondary"] else "")
                _append(state["report_file"], f"Events for year starting at {timestring(model, t)}\n{header}\n")
            state["curr_time"] = t
        if state["curr_time"] != t0:
            written = False
            if t0 >= state["next_report"]:
                cls.write_metrics(model, name)
                written = True
                state["next_report"] = t0 + state["report_interval"]
            if t0 >= state["next_metric"]:
                if not written:
                    cls.write_metrics(model, name)
                state["next_metric"] = t0 + state["metric_interval"]
                if state["calls"]["reset_interval_metrics"](model, state["mmo"]) != 1:
                    raise Throw(f"Failed to reset interval metrics for {state['mmo']} by metrics:{name}")
                state["metric_count"] = 0
                if log and not state["metric_equal_annual"]:
                    _append(state["report_file"], f"\nNew Metric Interval started at {timestring(model, t0)}\n\n")
            if t0 >= state["next_annual"]:
                if not written:
                    cls.write_metrics(model, name)
                state["next_annual"] = t0 + YEAR
                if state["calls"]["reset_annual_metrics"](model, state["mmo"]) != 1:
                    raise Throw(f"Failed to reset annual metrics for {state['mmo']} by metrics:{name}")
                state["annual_count"] = 0
                if log:
                    _append(state["report_file"], f"\nNew Annual Interval started at {timestring(model, t0)}\n\n")
            state["curr_time"] = t0
        state["clock"] = t
        return -min(state["next_metric"], state["next_annual"], state["next_report"])

    @classmethod
    def write_metrics(cls, model:Any, name:str) -> None:
        """`metrics::write_metrics()`: appends the indices to the report"""
        state = get_state(model, name)
        mmo = state["mmo"]
        text = "\n" + ", ".join(f"{metric} = {get_double(model, mmo, metric):f}" for metric, _ in state["indices"]) + "\n"
        if state["metric_interval"] != 0:
            values = [f"{metric} = {get_double(model, mmo, interval):f}" for metric, interval in state["indices"] if interval]
            text += ("Interval values: " + ", ".join(values) if values else "") + "\n"
        _append(state["report_file"], text)

    @classmethod
    def secondary(cls, model:Any, name:str) -> bool:
        """`metrics::secondary_interruptions_count`: secondary
        interruptions are counted"""
        return get_state(model, name)["secondary"]

    @classmethod
    def extra_data(cls, model:Any, name:str) -> Any:
        """`metrics::Extra_Data`: what the module metrics object's
        `init_reliability` returned"""
        return get_state(model, name)["extra"]

    @classmethod
    def interrupted_count(cls, model:Any, name:str) -> tuple[int,int]:
        """`get_interrupted_count_secondary()` (and
        `get_interrupted_count()`): the numbers of customers interrupted
        and, when counted, secondarily interrupted (else 0)"""
        state = get_state(model, name)
        count = sum(1 for x in state["customers"] if get_int(model, x, "customer_interrupted"))
        secondary = 0
        if state["secondary"]:
            secondary = sum(1 for x in state["customers"] if get_int(model, x, "customer_interrupted_secondary"))
        return count, secondary

    @classmethod
    def event_ended(cls, model:Any, name:str, event:str, fault:str, protective:str|None, # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals
            start:int, end:int, fault_type:str, implemented:str, customers:int, customers_secondary:int) -> None:
        """`metrics::event_ended()` and `event_ended_sec()`: computes the
        indices after an event of `eventgen` `event` on object `fault` and
        logs it"""
        state = get_state(model, name)
        result = state["calls"]["calc_metrics"](model, state["mmo"], customers, customers_secondary if state["secondary"] else 0,
            len(state["customers"]), end - start, state["metric_interval"])
        if result != 1:
            raise Throw(f"Metrics:{name} failed to perform a post-event metric update")
        state["metric_count"] += 1
        state["annual_count"] += 1
        if cls.report_event_log(model):
            fclass = model.objects[fault].oclass.name
            line = f"{state['annual_count']},{state['metric_count']},{timestring(model, start)},{timestring(model, end)},{fclass},{fault},{event},{protective or 'N/A'},{fault_type},{implemented},{customers}"
            if state["secondary"]:
                line += f",{customers_secondary}"
            _append(state["report_file"], line + "\n")

__all__ = ["Metrics"]
