"""The `reliability` package: docstrings, registration, classes, globals, and
event handlers"""

import os
import doctest
import importlib

import pytest

import reliability
from reliability import _common
from arras.oclass import Class
from arras.module import Module
from arras.model import Model
from arras import exitcodes

MODULES = ["reliability", "reliability.metrics", "reliability.eventgen", "reliability.cost"]
"""Modules whose docstring examples are tested (add each class module)"""

CLASSES = ["metrics", "eventgen", "cost"]
"""Classes in gridlabd's registration order"""

@pytest.mark.parametrize("name", MODULES)
def test_doctests(name):
    """The docstring examples give the output shown"""
    result = doctest.testmod(importlib.import_module(name), optionflags=doctest.ELLIPSIS)
    assert result.failed == 0

def test_readme():
    """README examples (doctest); the `reset` fixture runs each test in an
    empty folder with empty registries"""
    readme = os.path.join(os.path.dirname(__file__), "..", "..", "..", "README.md")
    with open(readme, encoding="utf-8") as fh:
        # code fences end the expected output
        text = "".join("\n" if line.startswith("```") else line for line in fh)
    test = doctest.DocTestParser().get_doctest(text, {}, "README.md", readme, 0)
    runner = doctest.DocTestRunner()
    runner.run(test)
    result = runner.summarize(verbose=False)
    assert result.failed == 0 and result.attempted > 0

GLOBALS = ["reliability::message_flags", "reliability::enable_subsecond_models",
    "reliability::maximum_event_length", "reliability::report_event_log",
    "reliability::deltamode_timestep", "default_cost_type"] + [f"reliability::{x}_{y}"
    for x in ("FOOD", "WATER", "SEPTIC", "GEN_BASIC", "GEN_COMFORT", "GEN_ALL", "LODGING",
        "BUSINESS", "ELDERCARE", "HEATING", "COOKING", "LIGHTS", "WAGES")
    for y in ("delay_time[h]", "fixed_cost[$]", "variable_cost[$/h]")]
"""Globals in gridlabd's creation order"""

def test_load():
    """GLM `module reliability;` registers the module, its classes in
    gridlabd's order, and its globals, once per process"""
    m = Model()
    m.read_glm("module reliability;\n")
    assert [x.name for x in reliability.classes()] == CLASSES
    assert Module.find("reliability") is not None
    names = [x for x in m.globals._vars if x in GLOBALS] # pylint: disable=protected-access
    assert names == GLOBALS
    for name in GLOBALS:
        assert m.globals.isdefined(name)
    globs = m.globals
    assert globs.getvalue("reliability::enable_subsecond_models") is False
    assert globs.getvalue("reliability::maximum_event_length") == 432000
    assert globs.getvalue("reliability::report_event_log") is True
    assert globs.getvalue("reliability::deltamode_timestep") == 10000000
    assert globs.get("default_cost_type") == "LIGHTS|COOKING|HEATING|FOOD"
    assert globs.getvalue("reliability::GEN_ALL_fixed_cost[$]") == 8000
    assert globs.getvalue("reliability::WATER_variable_cost[$/h]") == 6.25
    second = Model()
    second.read_glm("module reliability;\n")
    assert [x.name for x in reliability.classes()] == CLASSES

def test_classes():
    """Class properties, defaults, keywords, pass configurations, and
    readiness levels follow gridlabd's source (the full comparison is
    `test_validate_classes.py`; check here the defaults that `create()`
    sets, which the validation cannot see)"""
    Model().read_glm("module reliability;\n")
    metrics = Class.find("metrics", module="reliability")
    assert [p.name for p in metrics.properties()] == ["report_file", "customer_group",
        "module_metrics_object", "metrics_of_interest", "metric_interval", "report_interval"]
    assert metrics.find_property("report_interval").default == "31536000 s"
    assert metrics.trl == _common.TRL_DEMONSTRATED
    eventgen = Class.find("eventgen", module="reliability")
    defaults = {p.name: p.default for p in eventgen.properties()}
    assert defaults["failure_dist"] == "EXPONENTIAL"
    assert defaults["restoration_dist"] == "PARETO"
    assert float(defaults["failure_dist_param_1"]) == 1/2592000
    assert defaults["restoration_dist_param_2"] == "1.00027785496"
    assert defaults["max_outage_length"] == "432000 s"
    assert defaults["max_simultaneous_faults"] == "-1"
    assert defaults["switch_state"] == "1"
    assert list(eventgen.find_property("failure_dist").keywords)[0] == "TRIANGLE"
    cost = Class.find("cost", module="reliability")
    assert cost.find_property("total").unit == "$"
    assert cost.trl == _common.TRL_PROTOTYPE

def test_outside_run():
    """Handlers work only during a run"""
    with pytest.raises(reliability.ReliabilityError):
        reliability.sync("x", 0)

def test_not_module_object(helpers):
    """A reliability handler on another module's object fails the run"""
    runner = helpers.run('class test { double x; }\nobject test { name "t"; on_sync "python:reliability.sync"; }')
    assert runner.returncode == exitcodes.RUNERR
    assert "is not a reliability object" in runner.stderr[-1]

def test_function_lookup(helpers, faults):
    """`function()` finds the classmethods of the behavior classes of other
    modules' packages, through class inheritance, and nothing for classes
    of no package"""
    Module.find("faults").register_class("sub_link").set_parent("test_link")
    m = helpers.model('class test { double x; }\n'
        'object test_link { name "l"; }\nobject sub_link { name "s"; }\nobject test { name "t"; }')
    assert _common.function(m, "l", "create_fault").__wrapped__ == faults.create_fault
    assert _common.function(m, "s", "fix_fault").__wrapped__ == faults.fix_fault
    assert _common.function(m, "l", "nosuch") is None
    assert _common.function(m, "t", "create_fault") is None
    assert _common.label(m, "l") == "l"
