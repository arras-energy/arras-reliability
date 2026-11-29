"""The `eventgen` class: manual, random, added, switch, and external events,
with a stand-in faultable class (`conftest.Link`)"""
# pylint: disable=missing-function-docstring

import math
import random
import statistics

import pytest

from arras import exitcodes

from reliability import eventgen
from reliability._common import Throw

METRICS = 'object metrics { name "rm"; report_file "report.txt"; module_metrics_object "pm"; ' \
    'metrics_of_interest "SAIFI,SAIDI,CAIDI,MAIFI"; customer_group "groupid=CUSTOMERS"; }\n'

LINKS = 'object test_link { name "l1"; customers "m1"; }\nobject test_link { name "l2"; customers "m1 m2"; }\n'

def _eventgen(body:str, parent:str="rm") -> str:
    return f'object eventgen {{ name "eg"; {"parent " + parent + ";" if parent else ""} fault_type "SLG-A"; {body} }}\n'

def _run(helpers, glm:str, stop:str="2020-01-01 06:00:00", **kwargs):
    return helpers.run(helpers.NETWORK + METRICS + LINKS + glm, stop=stop, **kwargs)

def _events(helpers) -> list[list[str]]:
    report = helpers.lines("report.txt")
    start = next(i for i, x in enumerate(report) if x.startswith("Annual Event #")) + 1
    return [x.split(",") for x in report[start:] if x and x[0].isdigit()]

def test_manual(helpers, faults):
    """Manual events fault and restore at the listed times; the metrics
    parent logs each event and computes the indices"""
    glm = _eventgen('max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 01:30:00,'
        'l2,2020-01-01 03:00:00,2020-01-01 03:02:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert [x[:3] for x in faults.CALLS] == [("create_fault", "l1", "SLG-A"), ("fix_fault", "l1", 7),
        ("create_fault", "l2", "SLG-A"), ("fix_fault", "l2", 7)]
    assert faults.CALLS[0][3] == -1 # implemented fault before the fault
    assert _events(helpers) == [
        ["1", "1", "2020-01-01 01:00:00", "2020-01-01 01:30:00", "test_link", "l1", "eg", "N/A", "SLG-A", "IMPL", "1", "0"],
        ["2", "2", "2020-01-01 03:00:00", "2020-01-01 03:02:00", "test_link", "l2", "eg", "N/A", "SLG-A", "IMPL", "2", "0"],
    ]
    m = runner.model
    assert float(m.get_property("pm", "SAIFI")) == 0.5 # one sustained interruption of one customer of two
    assert float(m.get_property("pm", "SAIDI")) == 0.25 # half an hour
    assert float(m.get_property("pm", "MAIFI")) == 1.0 # two momentary interruptions of two customers

def test_manual_device_repair_secondary(helpers, faults):
    """The protective device `create_fault` returns is logged, its repair
    time lengthens the event, and secondary interruptions are counted"""
    glm = 'object test_link { name "l3"; customers "m2"; secondary "m1"; device "fuse1"; repair 600; }\n' + \
        _eventgen('manual_outages "l3,2020-01-01 01:00:00,2020-01-01 01:30:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert _events(helpers) == [["1", "1", "2020-01-01 01:00:00", "2020-01-01 01:40:00", "test_link", "l3", "eg",
        "fuse1", "SLG-A", "IMPL", "1", "1"]]
    assert faults.CALLS[0][4] is not None # the extra data of power_metrics

def test_manual_overlapping_count(helpers, faults):
    """A customer already interrupted is not counted again"""
    glm = _eventgen('manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00,'
        'l2,2020-01-01 01:30:00,2020-01-01 01:40:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert [x[5] for x in _events(helpers)] == ["l2", "l1"]
    assert [x[10] for x in _events(helpers)] == ["1", "1"]
    assert "WARNING [INIT]: event_gen:eg has the ability to generate more than 1 simultaneous fault - metrics may not be accurate" in runner.stderr
    assert len(faults.CALLS) == 4

def test_manual_limit(helpers, faults):
    """A manual event beyond the simultaneous fault limit is ignored"""
    glm = _eventgen('max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00,'
        'l2,2020-01-01 01:30:00,2020-01-01 01:40:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [2020-01-01 01:30:00 UTC]: Manual event 1 of eventgen:eg exceeded the simultaneous fault limit and was ignored" in runner.stderr
    assert [x[1] for x in faults.CALLS] == ["l1", "l1"]

def test_manual_long_outage(helpers, faults):
    """A manual outage longer than the maximum warns and is kept"""
    glm = _eventgen('max_outage_length 600 s; max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: outage length for object:l1 in eventgen:eg exceeds the defined maximum outage." in runner.stderr
    assert _events(helpers)[0][3] == "2020-01-01 02:00:00"
    assert len(faults.CALLS) == 2

def test_max_outage_limited(helpers, faults):
    """`max_outage_length` is limited to `maximum_event_length`"""
    glm = "#set reliability::maximum_event_length=300\n" + \
        _eventgen('max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 01:01:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: Maximum outage for eg was above global max - restricted to global max" in runner.stderr
    assert len(faults.CALLS) == 2

def test_minimum_timestep(helpers, faults):
    """With a minimum time step, events last at least one step"""
    glm = "#set minimum_timestep=60\n" + \
        _eventgen('max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 01:00:10";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: eventgen:eg - minimum_timestep set - all events at least 1 minimum step long" in runner.stderr
    assert "WARNING [INIT]: Outage length for object:l1 is less than the minimum timestep of 60 seconds, rounded to minimum timestep" in runner.stderr
    assert _events(helpers)[0][2:4] == ["2020-01-01 01:00:00", "2020-01-01 01:01:00"]
    assert len(faults.CALLS) == 2

def test_no_parent(helpers, faults):
    """Without a metrics parent, events happen but are not reported"""
    glm = _eventgen('manual_outages "l1,2020-01-01 01:00:00,2020-01-01 01:30:00";', parent="")
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: event_gen:eg does not have a metrics object as a parent -- metrics are not calculated." in runner.stderr
    assert [x[0] for x in faults.CALLS] == ["create_fault", "fix_fault"]
    assert faults.CALLS[0][4] is None
    assert _events(helpers) == []

@pytest.mark.parametrize("body,parent,error", [
    ('manual_outages "";', "rm", "Manual event generation specified, but no events listed in event_gen:eg"),
    ('manual_outages "l1,2020-01-01 01:00:00";', "rm", "event_gen:eg has an invalid manual list"),
    ('manual_outages "lx,2020-01-01 01:00:00,2020-01-01 02:00:00";', "rm", "eventgen:eg: fault object lx was not found!"),
    ('manual_outages "l1,2019-01-01 01:00:00,2020-01-01 02:00:00";', "rm", "Manual event time in eg must be AFTER the simulation start time"),
    ('manual_outages "l1,yesterday,2020-01-01 02:00:00";', "rm", "eventgen:eg: manual outage time 'yesterday' is not valid"),
    ('target_group "groupid=NONE";', "rm", "Failure to find devices for eg specified as: groupid=NONE"),
    ('target_group "nonsense";', "rm", "Failure to find devices for eg specified as: nonsense"),
    ('manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00";', "pm", "event_gen:eg must be parented to a metrics object to properly function."),
    ('max_simultaneous_faults 0; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00";', "rm", "event_gen:eg must have a valid maximum simultaneous fault count number"),
    ('max_simultaneous_faults -2; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00";', "rm", "event_gen:eg must have a valid maximum simultaneous fault count number"),
])
def test_init_errors(helpers, faults, body, parent, error): # pylint: disable=unused-argument
    runner = _run(helpers, _eventgen(body, parent))
    assert runner.returncode == exitcodes.INIERR
    errors = [x for x in runner.stderr if x.startswith("ERROR")]
    assert errors[0] == f"ERROR [INIT]: init_eventgen(obj=8;eg): {error}"

def test_deltamode(helpers, faults): # pylint: disable=unused-argument
    """The DELTAMODE flag warns without subsecond models and fails with them"""
    glm = 'object eventgen { name "eg"; parent rm; flags DELTAMODE; max_simultaneous_faults 1; manual_outages "l1,2020-01-01 01:00:00,2020-01-01 02:00:00"; }\n'
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: Eventgen:eg is flagged for deltamode, but reliability deltamode is not enabled" in runner.stderr
    runner = _run(helpers, "#set reliability::enable_subsecond_models=TRUE\n" + glm)
    assert runner.returncode == exitcodes.INIERR
    assert "ERROR [INIT]: init_eventgen(obj=8;eg): eventgen:eg: deltamode is not supported" in runner.stderr

def test_create_fault_fails(helpers, faults): # pylint: disable=unused-argument
    """A fault that cannot be induced fails the pass"""
    glm = 'object test_link { name "l3"; fail 1; }\n' + _eventgen('manual_outages "l3,2020-01-01 01:00:00,2020-01-01 02:00:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.RUNERR
    assert "ERROR [2020-01-01 01:00:00 UTC]: sync_eventgen(obj=9;eg): Failed to induce event on l3 (function 'create_fault' returned 0)" in runner.stderr

def test_no_fault_functions(helpers, faults): # pylint: disable=unused-argument
    """An object whose class publishes no `create_fault` fails the pass"""
    glm = _eventgen('manual_outages "m1,2020-01-01 01:00:00,2020-01-01 02:00:00";')
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.RUNERR
    assert "ERROR [2020-01-01 01:00:00 UTC]: sync_eventgen(obj=8;eg): Unable to induce event on m1 (function 'create_fault' not implemented)" in runner.stderr

RANDOM = 'target_group "class=test_link"; failure_dist EXPONENTIAL; failure_dist_param_1 0.0005; ' \
    'restoration_dist UNIFORM; restoration_dist_param_1 60; restoration_dist_param_2 600; '

def test_random(helpers, faults):
    """Random events: repeatable for a seed, restoration times within the
    distribution, fewer faults at once than the limit"""
    glm = "#set randomseed=7\n" + _eventgen(RANDOM + "max_simultaneous_faults 1;")
    runner = _run(helpers, glm, stop="2020-01-02 00:00:00")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    events = _events(helpers)
    assert len(events) > 10
    m = runner.model
    for event in events:
        length = m.globals.timestamp_from_string(event[3]) - m.globals.timestamp_from_string(event[2])
        assert 60 <= length < 600
    for one, two in zip(events, events[1:]):
        assert two[2] >= one[3] # one fault at a time
    calls = [x[:3] for x in faults.CALLS]
    faults.CALLS.clear()
    _run(helpers, glm, stop="2020-01-02 00:00:00")
    assert [x[:3] for x in faults.CALLS] == calls
    faults.CALLS.clear()
    _run(helpers, glm.replace("randomseed=7", "randomseed=8"), stop="2020-01-02 00:00:00")
    assert [x[:3] for x in faults.CALLS] != calls

def test_random_max_outage(helpers, faults): # pylint: disable=unused-argument
    """Random restoration times are limited to `max_outage_length`"""
    glm = "#set randomseed=7\n" + _eventgen(RANDOM + "max_outage_length 100 s;")
    runner = _run(helpers, glm, stop="2020-01-01 12:00:00")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    m = runner.model
    lengths = {m.globals.timestamp_from_string(x[3]) - m.globals.timestamp_from_string(x[2]) for x in _events(helpers)}
    assert max(lengths) == 100

def test_random_regen(helpers, faults):
    """Changed distribution parameters draw new times"""
    glm = "#set randomseed=7\n#set verbose=TRUE\n" + helpers.DRIVER + \
        _eventgen('target_group "class=test_link"; failure_dist_param_1 1e-9;')
    faults.CALLS.clear()
    helpers.Driver.WRITES = [("2020-01-01 03:00:00", "eg", "failure_dist_param_1", "0.01")]
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "VERBOSE [2020-01-01 03:00:00 UTC]: Distribution parameters changed for eg" in runner.stderr
    assert faults.CALLS and all(x[0] in ("create_fault", "fix_fault") for x in faults.CALLS)
    assert min(x[2] for x in _events(helpers)) >= "2020-01-01 03:00:00"

def test_controlled_switch(helpers, faults):
    """A controlled switch faults when opened and is repaired when closed"""
    glm = helpers.DRIVER + 'object test_link { name "sw"; customers "m2"; }\n' + \
        _eventgen('target_group "class=test_link"; failure_dist_param_1 1e-12; controlled_switch "sw";')
    helpers.Driver.WRITES = [("2020-01-01 01:00:00", "eg", "switch_state", "0"),
        ("2020-01-01 02:00:00", "eg", "switch_state", "1")]
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert [x[:3] for x in faults.CALLS] == [("create_fault", "sw", "SW-ABC"), ("fix_fault", "sw", 24)]
    out = "\n".join(runner.stdout)
    assert "Switch sw changing status to 0" in out and "Switch sw changing status to 1" in out
    # the repair is added 50 s before the time of the previous pass (01:00),
    # so it is due at once and logged at those times, as in gridlabd
    assert _events(helpers) == [["1", "1", "2020-01-01 00:59:10", "2020-01-01 01:00:00", "test_link", "sw", "eg", "N/A", "SW-ABC", "IMPL", "0", "0"]]

def test_controlled_switch_missing(helpers, faults): # pylint: disable=unused-argument
    glm = helpers.DRIVER + _eventgen('target_group "class=test_link"; controlled_switch "nosuch";')
    helpers.Driver.WRITES = [("2020-01-01 01:00:00", "eg", "switch_state", "0")]
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.RUNERR
    assert any(x.endswith("eventgen:eg: controlled switch nosuch was not found") for x in runner.stderr)

def test_add_event(helpers, faults):
    """Events added by other objects (after the first pass), with and
    without restoration"""
    helpers.Driver.WRITES = [("2020-01-01 00:30:00", "drv", "x", "1")]
    glm = helpers.DRIVER + _eventgen('manual_outages "l1,2020-01-01 05:00:00,2020-01-01 05:10:00";')
    m = helpers.model(helpers.NETWORK + METRICS + LINKS + glm, stop="2020-01-01 06:00:00")
    from arras.runner import Runner # pylint: disable=import-outside-toplevel
    added = []
    def hook(name, t): # pylint: disable=unused-argument
        model = Runner.current().model
        start = model.globals.timestamp_from_string("2020-01-01 01:00:00")
        if not added and t >= start - 1800:
            added.append(eventgen.Eventgen.add_event(model, "eg", "l2", "TLL", start, 600, -1, False))
            added.append(eventgen.Eventgen.add_event(model, "eg", "l1", "SLG-B", start + 60, eventgen.TS_NEVER, -1, False))
            added.append(eventgen.Eventgen.add_event(model, "eg", "l2", "TLL", start + 3600, 120, 5, True))
        return eventgen.TS_NEVER
    import sys # pylint: disable=import-outside-toplevel
    sys.modules["faults"].hook = hook
    m.read_glm('class hooker { double x; }\nobject hooker { name "h"; on_precommit "python:faults.hook"; }\n')
    runner = Runner(model=m)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert added == [1, 1, 1]
    assert [x[:3] for x in faults.CALLS] == [("create_fault", "l2", "TLL"), ("create_fault", "l1", "SLG-B"),
        ("fix_fault", "l2", 7), ("fix_fault", "l2", 5), ("create_fault", "l1", "SLG-A"), ("fix_fault", "l1", 7)]
    assert [x[2:4] + [x[8]] for x in _events(helpers)] == [
        ["2020-01-01 01:00:00", "2020-01-01 01:10:00", "TLL"],
        ["2020-01-01 02:00:00", "2020-01-01 02:02:00", "TLL"],
        ["2020-01-01 05:00:00", "2020-01-01 05:10:00", "SLG-A"]]

def test_external(helpers, faults):
    """External events are induced, then cleared when named again"""
    event = '{"e1": {"name": "ev1", "type": "SLG-C", "fault_object": "l1"}, "e2": {"name": "ev2", "type": "x", "fault_object": "nosuch"}}'
    glm = helpers.DRIVER + 'object eventgen { name "eg"; parent rm; use_external_faults TRUE; }\n'
    helpers.Driver.WRITES = [("2020-01-01 01:00:00", "eg", "external_fault_event", event),
        ("2020-01-01 02:00:00", "eg", "external_fault_event", '[{"name": "ev1"}]')]
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert [x[:2] for x in faults.CALLS] == [("create_fault", "l1"), ("clear_fault", "l1")]
    assert faults.CALLS[0][2] == "SLG-C"
    assert "WARNING [2020-01-01 01:00:00 UTC]: eventgen::parse_external_fault_event: no object with name nosuch was found. Ignoring fault event." in runner.stderr
    assert runner.model.get_property("eg", "external_fault_event") in ("", '""')

def test_external_parse_error(helpers, faults): # pylint: disable=unused-argument
    glm = helpers.DRIVER + 'object eventgen { name "eg"; parent rm; use_external_faults TRUE; }\n'
    helpers.Driver.WRITES = [("2020-01-01 01:00:00", "eg", "external_fault_event", "{nonsense")]
    runner = _run(helpers, glm)
    assert runner.returncode == exitcodes.RUNERR
    assert any(x.endswith("eventgent::parse_external_fault_events():Json parse failed to parse string = {nonsense") for x in runner.stderr)

@pytest.mark.parametrize("dist,a,b,mean", [
    (eventgen.UNIFORM, 2, 4, 3),
    (eventgen.NORMAL, 5, 1, 5),
    (eventgen.LOGNORMAL, 0, 0.5, math.exp(0.125)),
    (eventgen.BERNOULLI, 0.3, 0, 0.3),
    (eventgen.PARETO, 1, 3, 1.5),
    (eventgen.EXPONENTIAL, 0.5, 0, 2),
    (eventgen.RAYLEIGH, 2, 0, 2*math.sqrt(math.pi/2)),
    (eventgen.WEIBULL, 2, 1, 2),
    (eventgen.GAMMA, 3, 2, 6),
    (eventgen.GAMMA, 0.5, 2, 1),
    (eventgen.GAMMA, 14.5, 1, 14.5),
    (eventgen.BETA, 2, 3, 0.4),
    (eventgen.TRIANGLE, 0, 6, 3),
])
def test_distributions(dist, a, b, mean):
    """gridlabd's formulas give the distributions' means"""
    rng = random.Random(1)
    values = [eventgen.random_value(rng, dist, a, b) for _ in range(20000)]
    assert statistics.mean(values) == pytest.approx(mean, rel=0.05)

@pytest.mark.parametrize("dist,a,b,error", [
    (eventgen.PARETO, 1, 0, "random_pareto(m=1, k=0): k must be greater than 1"),
    (eventgen.EXPONENTIAL, 0, 0, "random_exponential(l=0): l must be greater than 0"),
    (eventgen.WEIBULL, 1, -1, "random_weibull(l=1, k=-1): k must be greater than 0"),
])
def test_distribution_errors(dist, a, b, error):
    with pytest.raises(Throw, match=error.replace("(", r"\(").replace(")", r"\)")):
        eventgen.random_value(random.Random(1), dist, a, b)

def test_distribution_error_in_run(helpers, faults): # pylint: disable=unused-argument
    runner = _run(helpers, _eventgen('target_group "class=test_link"; failure_dist PARETO; failure_dist_param_2 0;'))
    assert runner.returncode == exitcodes.INIERR
    assert "ERROR [INIT]: init_eventgen(obj=8;eg): random_pareto(m=3.85802e-07, k=0): k must be greater than 1" in runner.stderr
