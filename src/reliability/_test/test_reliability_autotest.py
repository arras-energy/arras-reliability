"""The gridlabd `reliability` module autotests, ported to `arras`

Each GLM file in `data/` is a gridlabd autotest from
`module/reliability/autotest/` with the changes listed in `data/README.md`.
Files whose name ends in `_err` must fail with the exit code and first
error of `ERRORS`; the others must succeed without errors. Each runs in its
own empty folder, with the data copied there.
"""

import os
import glob

import pytest

from arras import exitcodes
from arras.runner import Runner

DATA = os.path.join(os.path.dirname(__file__), "data")
TESTS = sorted(os.path.basename(x) for x in glob.glob(os.path.join(DATA, "test_*.glm")))

NOT_PORTED = [
    "test_deltamode_deterministic_err.glm",
    "test_deltamode_eventgen_overrun_err.glm",
    "test_deltamode_random_err.glm",
    "test_deterministic.glm",
    "test_deterministic_minTS.glm",
    "test_eventgen_random.glm",
    "test_eventgen_random_minTS.glm",
    "test_fault_current_4_node.glm",
]
"""gridlabd autotests not ported, with the reason in `data/README.md`: they
fault powerflow objects, which `arras-powerflow` does not support yet, and
the `_err` files test deltamode"""

ERRORS: dict[str,tuple[int,str]] = {}
"""Exit code and first error line of each `_err` autotest"""

def autotest(helpers, file:str) -> Runner:
    """Run an autotest in the working folder, with the data copied there"""
    helpers.copy_data(os.getcwd())
    return Runner(file)

def test_files():
    """Every gridlabd autotest of the module is ported or listed in
    `NOT_PORTED`, and every `_err` autotest has its expected error"""
    assert len(TESTS) + len(NOT_PORTED) == 9 # the number of gridlabd autotests
    assert set(ERRORS) == {x for x in TESTS if x.endswith("_err.glm")}

@pytest.mark.parametrize("file", TESTS)
def test_autotest(helpers, file):
    """Each autotest succeeds, or fails with the expected first error"""
    runner = autotest(helpers, file)
    if file.endswith("_err.glm"):
        code, error = ERRORS[file]
        assert runner.returncode == code, runner.stderr
        assert runner.stderr[0] == error
    else:
        assert runner.returncode == exitcodes.SUCCESS, runner.stderr
        assert runner.stderr == []

def test_cost_total(helpers):
    """`test_cost.glm`: a 192-hour outage with the default cost types costs
    72 (FOOD) + 482 (HEATING) + 370 (COOKING) + 388 (LIGHTS)"""
    runner = autotest(helpers, "test_cost.glm")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    rows = [x for x in helpers.lines("test_cost_total.csv") if not x.startswith("#")]
    assert rows == ["2020-07-01 00:00:00 PDT,+0", "2020-07-31 00:00:00 PDT,+1312"]
