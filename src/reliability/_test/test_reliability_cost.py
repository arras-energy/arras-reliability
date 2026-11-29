"""The `cost` class: outage costs of a triplex meter's customer"""

import pytest

from arras import exitcodes
from arras.runner import Runner

def _glm(outages:list[tuple[str,str]], cost:str="") -> str:
    with open("outage.csv", "w", encoding="utf-8") as fh:
        for when, value in outages:
            fh.write(f"{when},{value}\n")
    return f"""module powerflow;
module tape;
object triplex_meter {{ name "m"; phases AS; nominal_voltage 120; bustype SWING;
    object player {{ file "outage.csv"; property "customer_interrupted"; }}; }}
object cost {{ name "c"; parent "m"; {cost} }}
"""

def _total(runner) -> float:
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    return float(runner.model.get_property("c", "total").split()[0])

def test_default_types(helpers):
    """A 192-hour outage with the default types: FOOD 72, HEATING
    100 + 2*191, COOKING 100 + 1.5*180, LIGHTS 100 + 1.5*192"""
    glm = _glm([("2020-07-10 00:00:00", "TRUE"), ("2020-07-18 00:00:00", "FALSE")])
    runner = helpers.run(glm, start="2020-07-01 00:00:00", stop="2020-07-31 00:00:00")
    assert _total(runner) == pytest.approx(72 + 482 + 370 + 388)
    assert runner.model.get_property("c", "type") == "LIGHTS|COOKING|HEATING|FOOD"

@pytest.mark.parametrize("types,hours,expected", [
    ("WATER", 0.5, 0), # shorter than the delay
    ("WATER", 3, 6.25*2),
    ("SEPTIC|GEN_BASIC", 25, 1492 + 4000 + 39*25),
    ("GEN_COMFORT|GEN_ALL", 2, 4000 + 83*2 + 8000 + 222*2),
    ("LODGING|BUSINESS|ELDERCARE|WAGES", 73, 12.5*25 + 10*1 + 12.5*49 + 12*25),
])
def test_types(helpers, types, hours, expected):
    """Each type adds its fixed and variable costs past its delay"""
    end = f"2020-01-0{1 + int(hours)//24} {int(hours)%24:02d}:{int(hours*60)%60:02d}:00"
    glm = _glm([("2020-01-01 00:00:00", "TRUE"), (end, "FALSE")], f'type "{types}";')
    runner = helpers.run(glm, start="2020-01-01 00:00:00", stop="2020-01-10 00:00:00")
    assert _total(runner) == pytest.approx(expected)

def test_two_outages_and_globals(helpers):
    """Costs accumulate over outages and use the globals as they are when
    each outage ends; `default_cost_type` gives the types of objects that
    set none"""
    glm = _glm([("2020-01-01 01:00:00", "TRUE"), ("2020-01-01 03:00:00", "FALSE"),
        ("2020-01-02 01:00:00", "TRUE"), ("2020-01-02 03:00:00", "FALSE")])
    m = helpers.model(glm, start="2020-01-01 00:00:00", stop="2020-01-03 00:00:00")
    m.globals.set("default_cost_type", "LIGHTS")
    m.globals.set("reliability::LIGHTS_fixed_cost[$]", 10)
    runner = Runner(model=m)
    assert _total(runner) == pytest.approx(2 * (10 + 1.5*2))
    assert runner.model.get_property("c", "type") == "LIGHTS"

def test_outage_in_progress(helpers):
    """An outage that has not ended costs nothing yet"""
    glm = _glm([("2020-01-01 01:00:00", "TRUE")])
    runner = helpers.run(glm, start="2020-01-01 00:00:00", stop="2020-01-03 00:00:00")
    assert _total(runner) == 0

def test_parent_errors(helpers):
    """The parent must be a triplex meter"""
    runner = helpers.run('module powerflow;\nobject cost { name "c"; }')
    assert runner.returncode == exitcodes.INIERR
    assert runner.stderr[0] == "ERROR [INIT]: init_cost(obj=0;c): parent is not a triplex_meter object"
    runner = helpers.run('module powerflow;\nobject node { name "n"; phases ABCN; nominal_voltage 7200; bustype SWING; }\n'
        'object cost { name "c"; parent "n"; }')
    assert runner.returncode == exitcodes.INIERR
    assert runner.stderr[0] == "ERROR [INIT]: init_cost(obj=1;c): parent is not a triplex_meter object"
