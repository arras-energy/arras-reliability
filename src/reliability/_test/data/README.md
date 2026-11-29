Test data
---------

The gridlabd reliability autotests ported to `arras`, and their players.

## Source

| File | Source | Changes |
| ---- | ------ | ------- |
| `test_cost.glm` | `test_cost.glm` | see below |
| `test_cost_outage.csv` | `test_cost_outage.csv` | time zone abbreviations removed |

Ported from [arras-energy/gridlabd](https://github.com/arras-energy/gridlabd)
`master` at 076e78a (2026-08-16), `module/reliability/autotest/`, on
2026-11-28.

## Changes made for `arras`

`test_cost.glm`:

- the `#ifexist` block that finds the player in the parent folder is
  removed (`arras` does not support `#ifexist`; the test runs in a folder
  with the data copied there), and the player's file is
  `test_cost_outage.csv`;
- the time zone is the IANA `America/Los_Angeles` (gridlabd:
  `US/CA/San Francisco`), and the clock times have no `PDT`;
- the triplex meter is a `SWING` bus, since `arras-powerflow` fails a
  network without one (`no swing bus found`);
- `../test_reliability_autotest.py` checks the recorded total, 1312 $
  (gridlabd's autotest checks only that the run succeeds).

## Not ported

These fault powerflow objects with `eventgen` objects, which needs the
faults of `arras-powerflow` (`create_fault`, `fix_fault`, and
`customer_interrupted` set by the solution, and a `fault_check` that
accepts a reliability `eventgen`; `DESIGN.md` 16.8;
arras-energy/arras-powerflow#7, #8, #9), and the deltamode
ones also need deltamode (16.5). Port them, with their players and the
asserted index values (`deterministic_*.csv`, `random_*.csv`,
`*_within.player`, `*_fault_current_*.player`), when those exist:

| File | Tests | Also needs |
| ---- | ----- | ---------- |
| `test_deterministic.glm` | manual faults of lines, fuses, and switches on the IEEE 37-node feeder; indices asserted | |
| `test_deterministic_minTS.glm` | the same with a minimum time step | |
| `test_eventgen_random.glm` | random faults on the IEEE 37-node feeder; indices asserted | gridlabd's random numbers |
| `test_eventgen_random_minTS.glm` | the same with a minimum time step | gridlabd's random numbers |
| `test_fault_current_4_node.glm` | fault currents on the IEEE 4-node feeder | fault currents |
| `test_deltamode_deterministic_err.glm` | manual faults in deltamode (expected to fail) | deltamode |
| `test_deltamode_random_err.glm` | random faults in deltamode (expected to fail) | deltamode |
| `test_deltamode_eventgen_overrun_err.glm` | an event past the stop time in deltamode (expected to fail) | deltamode |

The random autotests assert values that depend on gridlabd's random
number sequences, which `eventgen` does not reproduce (16.6), so they
would need new expected values.
