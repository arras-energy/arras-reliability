"""Fixtures for the `reliability` module tests"""

import os
import sys
import types
import shutil

import pytest

from arras.oclass import Class
from arras.module import Module
from arras.model import Model
from arras.runner import Runner
from arras._core import TS_NEVER

DATA = os.path.join(os.path.dirname(__file__), "data")
"""Test data folder"""

collect_ignore = ["data"]
"""The data folder holds autotests and their files, not pytest tests"""

@pytest.fixture(autouse=True)
def reset(tmp_path, monkeypatch):
    """Start each test in an empty folder with empty class and module
    registries"""
    monkeypatch.chdir(tmp_path)
    Class.reset()
    Module.reset()
    yield
    Class.reset()
    Module.reset()

def copy_data(folder:str) -> None:
    """Copy the test data into `folder`"""
    for name in os.listdir(DATA):
        if os.path.isfile(os.path.join(DATA, name)):
            shutil.copy(os.path.join(DATA, name), folder)

def model(glm:str, start:str="2020-01-01 00:00:00", stop:str|None=None, timezone:str="UTC") -> Model:
    """A model with a clock, the reliability module, and GLM text"""
    m = Model()
    m.read_glm(f"""clock {{ timezone "{timezone}"; starttime "{start}"; stoptime "{stop or start}"; }}
module reliability;
{glm}
""")
    return m

def run(glm:str, *args:str, **kwargs) -> Runner:
    """Run `model(glm, ...)`"""
    return Runner(*args, model=model(glm, **kwargs))

def lines(file:str) -> list[str]:
    """Lines of a file"""
    with open(file, encoding="utf-8") as fh:
        return fh.read().splitlines()

NETWORK = """module powerflow { solver_method NR; }
object node { name "n"; phases ABCN; nominal_voltage 7200; bustype SWING; }
object fault_check { name "fc"; }
object power_metrics { name "pm"; base_time_value 1 h; }
object meter { name "m1"; phases ABCN; nominal_voltage 7200; groupid "CUSTOMERS"; parent n; }
object meter { name "m2"; phases ABCN; nominal_voltage 7200; groupid "CUSTOMERS"; parent n; }
"""
"""A minimal powerflow network with a `power_metrics` object (which needs a
`fault_check`, so a swing node) and two customer meters `m1` and `m2`
(group `CUSTOMERS`)"""

class Link:
    """Behavior of the stand-in class `test_link` of the stand-in module
    `faults`: `create_fault` interrupts the meters its `customers` lists
    (and secondarily those of `secondary`), `fix_fault` restores them; both
    record their calls in `CALLS`"""

    CALLS: list[tuple] = []
    """Calls made: `(function, object, arguments...)`"""

    @classmethod
    def _set(cls, model, name, value):
        for prop, flag in (("customers", "customer_interrupted"), ("secondary", "customer_interrupted_secondary")):
            for meter in str(model.get_property(name, prop) or "").split():
                model.set_property(meter, flag, value)

    @classmethod
    def create_fault(cls, model, name, fault_type, implemented, extra): # pylint: disable=too-many-arguments,too-many-positional-arguments
        """`create_fault`: fails when `fail` is set"""
        cls.CALLS.append(("create_fault", name, fault_type, implemented, extra))
        if model.get_property(name, "fail") == "1":
            return 0, None, implemented, 0
        cls._set(model, name, "TRUE")
        device = str(model.get_property(name, "device") or "") or None
        return 1, device, 7, int(float(model.get_property(name, "repair") or 0))

    @classmethod
    def fix_fault(cls, model, name, implemented, extra):
        """`fix_fault`"""
        cls.CALLS.append(("fix_fault", name, implemented, extra))
        cls._set(model, name, "FALSE")
        return 1, implemented, "IMPL"

    @classmethod
    def clear_fault(cls, model, name, implemented):
        """`clear_fault` (external events)"""
        cls.CALLS.append(("clear_fault", name, implemented))
        cls._set(model, name, "FALSE")
        return 1, implemented, "IMPL"

class Driver:
    """Property writes at given times, made by an object with the handlers
    `on_precommit "python:faults.precommit"` (the writes due, before the
    presync pass) and `on_sync "python:faults.sync"` (the time of the next
    write); `WRITES` lists `(time, object, property, value)`"""

    WRITES: list[tuple[str,str,str,str]] = []

    @staticmethod
    def _writes(model):
        return sorted((model.globals.timestamp_from_string(when), obj, prop, value) for when, obj, prop, value in Driver.WRITES)

    @staticmethod
    def precommit(name, t): # pylint: disable=unused-argument
        """Make the writes due"""
        model = Runner.current().model
        for when, obj, prop, value in Driver._writes(model):
            if when == t:
                model.set_property(obj, prop, value)
        return TS_NEVER

    @staticmethod
    def sync(name, t): # pylint: disable=unused-argument
        """Time of the next write"""
        model = Runner.current().model
        return next((when for when, _, _, _ in Driver._writes(model) if when > t), TS_NEVER)

DRIVER = 'class driver { double x; }\nobject driver { name "drv"; on_precommit "python:faults.precommit"; on_sync "python:faults.sync"; }\n'
"""GLM of the `Driver` object"""

@pytest.fixture(name="faults")
def fixture_faults():
    """The stand-in module `faults` with its class `test_link` (behavior
    `Link`), registered for the test, and the property writes of `Driver`"""
    package = types.ModuleType("faults")
    package.load = lambda model: None
    package.precommit = Driver.precommit
    package.sync = Driver.sync
    Driver.WRITES = []
    package._BY_NAME = {"test_link": Link} # pylint: disable=protected-access
    sys.modules["faults"] = package
    oclass = Module.load("faults").register_class("test_link")
    for prop in ("customers", "secondary", "device"):
        oclass.publish(prop, "char1024")
    oclass.publish("fail", "int32")
    oclass.publish("repair", "double")
    Link.CALLS = []
    yield Link
    del sys.modules["faults"]

class Helpers: # pylint: disable=too-few-public-methods
    """The helpers of this module, for tests (as the `helpers` fixture)"""
    DATA = DATA
    copy_data = staticmethod(copy_data)
    model = staticmethod(model)
    run = staticmethod(run)
    lines = staticmethod(lines)
    NETWORK = NETWORK
    DRIVER = DRIVER
    Driver = Driver

@pytest.fixture(name="helpers")
def fixture_helpers():
    """The helpers of this module"""
    return Helpers
