"""@private Helpers shared by the reliability classes

Runner access and messages (gridlabd `gl_error()`, `gl_warning()`, ...,
and the `INIT_CATCHALL()` and `SYNC_CATCHALL()` messages), technology
readiness levels, the state that each object keeps between its event
handlers, and the functions that the classes call on objects of other
modules (gridlabd `gl_get_function()`). The gridlabd core behavior that
module packages share (local time, timestamps, unit conversion) is in
`arras._core` (`arras` decision 1.16) and the property value helpers in
`arras._values` (`arras` decision 1.18); import what the classes need
from them here, so the class modules import every helper from this
module.
"""

import sys
import weakref
from typing import Any, Callable

from arras import exitcodes
from arras.exceptions import ArrasException

# pylint: disable=unused-import
from arras._core import (TS_ZERO, TS_NEVER, TS_INVALID, localtime, to_timestamp, gl_output,
    to_double)
from arras._values import get_double, get_int, get_text, set_double, set_int, set_text, fmt
# pylint: enable=unused-import

MODULE = "reliability"
"""Module name"""

TRL_UNKNOWN, TRL_PRINCIPLE, TRL_CONCEPT, TRL_PROOF, TRL_STANDALONE, TRL_INTEGRATED, \
    TRL_DEMONSTRATED, TRL_PROTOTYPE, TRL_QUALIFIED, TRL_PROVEN = range(10)
"""Technology readiness levels (gridlabd `TECHNOLOGYREADINESSLEVEL`)"""

YEAR = 31536000
"""Seconds in a 365-day year, gridlabd's annual interval"""

class ReliabilityError(ArrasException):
    """Reliability module error"""

class Throw(Exception):
    """gridlabd `GL_THROW()`/`throw`: caught by the event handler, which
    writes the `INIT_CATCHALL()` or `SYNC_CATCHALL()` message"""

#
# Runner access and messages
#
def runner() -> Any:
    """Runner of the calling thread

    Exceptions
    ----------
    - `ReliabilityError`: no simulation is running in the calling thread
    """
    from arras.runner import Runner # pylint: disable=import-outside-toplevel
    current = Runner.current()
    if current is None:
        raise ReliabilityError(f"{MODULE} handlers run only during an "
            "arras.runner.Runner simulation")
    return current

def gl_error(message:str) -> None:
    """`gl_error()`: an error line; the run goes on but ends with exit code
    `RUNERR`, as gridlabd's `output_error()` sets it"""
    current = runner()
    current.error(message)
    current.setexitcode(exitcodes.RUNERR)

def gl_warning(message:str) -> None:
    """`gl_warning()`: a warning line"""
    runner().warning(message)

def gl_verbose(message:str) -> None:
    """`gl_verbose()`: a verbose line"""
    runner().verbose(message)

#
# Objects
#
def label(model:Any, name:str) -> str:
    """`obj->name?obj->name:"unnamed"`: the object's name, or `unnamed`
    for an object that `arras` named after its class and id"""
    obj = model.objects[name]
    if name == f"{obj.oclass.name}:{obj.id}":
        return "unnamed"
    return name

def object_id(model:Any, name:str) -> int:
    """`obj->id`"""
    return model.objects[name].id

def catchall(event:str, model:Any, name:str, err:Exception) -> None:
    """`INIT_CATCHALL()` and `SYNC_CATCHALL()`: the error message gridlabd
    writes when a class function throws"""
    cname = model.objects[name].oclass.name
    gl_error(f"{event}_{cname}(obj={object_id(model, name)};{label(model, name)}): {err}")

def parent(model:Any, name:str) -> str|None:
    """Name of the object's parent, or `None`"""
    value = model.objects[name].get("parent")
    return str(value) if value else None

def ref(model:Any, name:str, prop:str) -> str|None:
    """Name of the object an `object` property refers to, or `None` when
    it is empty or names no object"""
    value = str(model.get_property(name, prop) or "").strip()
    return value if value and value in model.objects else None

def isa(model:Any, name:str|None, cname:str, module:str) -> bool:
    """`gl_object_isa(obj, cname, module)`: the object's class is `cname`
    of `module`, or inherits from it"""
    if name is None or name not in model.objects:
        return False
    oclass = model.objects[name].oclass
    while oclass is not None:
        if oclass.name == cname and oclass.module == module:
            return True
        oclass = getattr(oclass, "parent", None)
    return False

def property_type(model:Any, name:str, prop:str) -> str|None:
    """Type of a property of an object (`None` when it has none)"""
    spec = model.objects[name].oclass.find_property(prop)
    return None if spec is None else spec.ptype

def flags(model:Any, name:str) -> set[str]:
    """Keywords of the object's `flags` header"""
    return {x.strip() for x in str(model.objects[name].get("flags") or "").split("|") if x.strip()}

def _behaviors(module:str|None) -> dict[str,Any]:
    """Behavior classes of a module package that the model loaded: its
    `_common.BEHAVIORS` (as `powerflow`), else its `_BY_NAME` (as the
    packages made from the module template)"""
    package = sys.modules.get(module) if module else None
    if package is None or not callable(getattr(package, "load", None)):
        return {}
    table = getattr(getattr(package, "_common", None), "BEHAVIORS", None)
    if not isinstance(table, dict):
        table = getattr(package, "_BY_NAME", None)
    return table if isinstance(table, dict) else {}

def function(model:Any, name:str, fname:str) -> Callable|None:
    """`gl_get_function(obj, fname)`: the function `fname` that the
    object's class publishes, as a classmethod of the behavior class of the
    object's class (or of the nearest class it inherits from) in the
    package of that class's module; `None` when it publishes none. An
    `arras` exception that the function raises is raised as `Throw`, as a
    `GL_THROW()` in gridlabd's function reaches the caller's catchall."""
    oclass = model.objects[name].oclass
    while oclass is not None:
        behavior = _behaviors(oclass.module).get(oclass.name)
        if behavior is not None:
            call = getattr(behavior, fname, None)
            if not callable(call):
                return None
            def wrapper(*args:Any, **kwargs:Any) -> Any:
                try:
                    return call(*args, **kwargs)
                except ArrasException as err:
                    raise Throw(str(err)) from err
            wrapper.__wrapped__ = call # type: ignore[attr-defined]
            return wrapper
        oclass = getattr(oclass, "parent", None)
    return None

def timestring(model:Any, ts:int) -> str:
    """`%04d-%02d-%02d %02d:%02d:%02d` of `gl_localtime(ts)`"""
    if ts >= TS_NEVER or ts < 0:
        return "NEVER" if ts >= TS_NEVER else "INVALID"
    return localtime(model, ts).strftime("%Y-%m-%d %H:%M:%S")

#
# Globals
#
def global_bool(model:Any, name:str) -> bool:
    """Value of a `bool` global (as a value or as text)"""
    value = model.globals.getvalue(name)
    if isinstance(value, str):
        return value.strip().upper() in ("TRUE", "YES", "ON", "1")
    return bool(value)

def global_double(model:Any, name:str, unit:str|None=None) -> float:
    """Value of a `double` global (as a value or as text, in `unit`)"""
    value = model.globals.getvalue(name)
    if isinstance(value, str):
        return to_double(value, unit)
    return float(value or 0)

#
# Object state kept between handler calls
#
_STATE: "weakref.WeakKeyDictionary[Any,dict[str,Any]]" = weakref.WeakKeyDictionary()

def get_state(model:Any, name:str) -> Any:
    """State saved by `set_state()` for an object of a model, or `None`"""
    return _STATE.get(model, {}).get(name)

def set_state(model:Any, name:str, state:Any) -> None:
    """Save the state of an object of a model (dropped with the model)"""
    _STATE.setdefault(model, {})[name] = state
