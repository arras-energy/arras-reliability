"""The `metrics` class: customers, indices, report file, and intervals"""

import pytest

from arras import exitcodes

METRICS = 'object metrics {{ name "rm"; report_file "report.txt"; module_metrics_object "pm"; ' \
    'metrics_of_interest "{metrics}"; customer_group "{group}"; {extra} }}'

def _metrics(metrics:str="SAIFI,SAIDI", group:str="groupid=CUSTOMERS", extra:str="") -> str:
    return METRICS.format(metrics=metrics, group=group, extra=extra)

def test_report_header(helpers):
    """The report file starts with the model name, the customer count, the
    module metrics object's extra text, and the event log header"""
    runner = helpers.run(helpers.NETWORK + _metrics())
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    report = helpers.lines("report.txt")
    assert report[:6] == ["Reliability report for ", "Number of customers = 2", "",
        "1366 metrics based around 1-hour base (outage-hours)", "",
        "Events for year starting at 2020-01-01 00:00:00"]
    assert report[6].endswith(",Number customers affected,Secondary number of customers affected")

def test_no_event_log(helpers):
    """Without `report_event_log` the event log is not written"""
    runner = helpers.run("#set reliability::report_event_log=FALSE\n" + helpers.NETWORK + _metrics())
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert helpers.lines("report.txt")[-2:] == ["1366 metrics based around 1-hour base (outage-hours)", ""]

def test_no_secondary(helpers):
    """Customers without `customer_interrupted_secondary`: a warning, and
    the log has no secondary column"""
    glm = helpers.NETWORK + 'class customer { bool customer_interrupted; }\n' \
        'object customer { name "c1"; groupid "C"; }\n' + _metrics(group="groupid=C")
    runner = helpers.run(glm)
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "WARNING [INIT]: Unable to find secondary interruption flag, no secondary interruptions recorded in metrics:rm" in runner.stderr
    assert helpers.lines("report.txt")[-1].endswith(",Number customers affected")

def test_intervals(helpers):
    """Reports at the report interval, interval indices and resets at the
    metric interval, annual resets after 365 days"""
    glm = helpers.NETWORK + _metrics(extra="metric_interval 86400 s; report_interval 172800 s;")
    runner = helpers.run(glm, stop="2021-01-03 00:00:00")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    report = helpers.lines("report.txt")
    assert report.count("SAIFI = 0.000000, SAIDI = 0.000000") > 300
    assert report.count("Interval values: SAIFI = 0.000000, SAIDI = 0.000000") > 300
    assert "New Metric Interval started at 2020-01-02 00:00:00" in report
    assert "New Annual Interval started at 2020-12-31 00:00:00" in report

def test_annual_metric_interval(helpers):
    """A metric interval of a year writes no interval headers"""
    glm = helpers.NETWORK + _metrics(extra="metric_interval 31536000 s;")
    runner = helpers.run(glm, stop="2021-01-03 00:00:00")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    report = helpers.lines("report.txt")
    assert not any(x.startswith("New Metric Interval") for x in report)
    assert "New Annual Interval started at 2020-12-31 00:00:00" in report

def test_no_interval_metric(helpers):
    """Metrics without an `_int` property report no interval value"""
    glm = helpers.NETWORK + _metrics("ASAI,SAIFI", extra="metric_interval 86400 s; report_interval 86400 s;")
    runner = helpers.run(glm, stop="2020-01-03 00:00:00")
    assert runner.returncode == exitcodes.SUCCESS, runner.stderr
    assert "Interval values: ASAI = 1.000000, SAIFI = 0.000000" in helpers.lines("report.txt")

@pytest.mark.parametrize("glm,error", [
    ('object metrics { name "rm"; }', "Please specify a module metrics object for metrics:rm"),
    ('object metrics { name "rm"; module_metrics_object "n"; }', "Unable to map reliability init function on n in rm"),
    (_metrics(""), "No indices of interest specified for metrics:rm"),
    (_metrics("X"), "No indices of interest specified for metrics:rm"),
    (_metrics("SAIFI,XYZ"), "Unable to find metric XYZ in object pm for metric:rm"),
    (_metrics("base_time_value,report_file"), "Unable to find metric report_file in object pm for metric:rm"),
    ('object metrics { name "rm"; module_metrics_object "pm"; metrics_of_interest "SAIFI"; }',
        "Please specify a proper report file name if you would like an output file from metrics:rm"),
    (_metrics(group=""), "Failure to find devices for rm specified as: "),
    (_metrics(group="groupid=NONE"), "Failure to find devices for rm specified as: groupid=NONE"),
    (_metrics(group="nonsense"), "Failure to find devices for rm specified as: nonsense"),
    (_metrics(group="name=n"), "Unable to find interrupted flag for customer object n in metrics:rm"),
])
def test_init_errors(helpers, glm, error):
    """Initialization errors, with gridlabd's messages"""
    runner = helpers.run(helpers.NETWORK + glm)
    assert runner.returncode == exitcodes.INIERR
    errors = [x for x in runner.stderr if x.startswith("ERROR")]
    assert errors[0] == f"ERROR [INIT]: init_metrics(obj=5;rm): {error}"

def test_secondary_missing(helpers):
    """When the first customer counts secondary interruptions, all must"""
    glm = helpers.NETWORK + 'class customer { bool customer_interrupted; }\n' \
        'object customer { name "c1"; groupid "CUSTOMERS"; }\n' + _metrics()
    runner = helpers.run(glm)
    assert runner.returncode == exitcodes.INIERR
    assert runner.stderr[-2].endswith("Unable to find secondary interruption flag for customer object c1 in metrics:rm")

def test_report_file_error(helpers):
    """A report file that cannot be written"""
    runner = helpers.run(helpers.NETWORK + _metrics(extra='report_file "nosuch/report.txt";'))
    assert runner.returncode == exitcodes.INIERR
    assert "Unable to create the report file 'nosuch/report.txt' for metrics:rm" in runner.stderr[-2]

def test_module_metrics_errors(helpers):
    """Errors that the module metrics object raises (no `fault_check`)
    reach the catchall, as gridlabd's `GL_THROW()`"""
    glm = helpers.NETWORK.replace('object fault_check { name "fc"; }\n', '') + _metrics()
    runner = helpers.run(glm)
    assert runner.returncode == exitcodes.INIERR
    assert "init_metrics(obj=4;rm): power_metrics failed to map fault_check object!" in runner.stderr[-2]

class Bad: # pylint: disable=too-few-public-methods
    """A module metrics object whose functions fail"""
    FAIL = ""
    @classmethod
    def init_reliability(cls, model, name, caller): # pylint: disable=unused-argument,missing-function-docstring
        return None if cls.FAIL == "init" else 1
    @classmethod
    def reset_interval_metrics(cls, model, name): # pylint: disable=unused-argument,missing-function-docstring
        return 0 if cls.FAIL == "interval" else 1
    @classmethod
    def reset_annual_metrics(cls, model, name): # pylint: disable=unused-argument,missing-function-docstring
        return 0 if cls.FAIL == "annual" else 1
    @classmethod
    def calc_metrics(cls, model, name, *args): # pylint: disable=unused-argument,missing-function-docstring
        return 0
    @classmethod
    def logfile_extra(cls, model, name): # pylint: disable=unused-argument,missing-function-docstring
        return "" if cls.FAIL == "extra" else "x\n"

@pytest.mark.parametrize("fail,error", [
    ("init", "Unable to map reliability init function on b in rm"),
    ("interval", "Failed to reset interval metrics for b by metrics:rm"),
    ("annual", "Failed to reset annual metrics for b by metrics:rm"),
    ("extra", "Failed to write extra header material for b in rm"),
])
def test_module_metrics_results(helpers, faults, fail, error):
    """Results of the module metrics object's functions that report
    failures"""
    faults.CALLS.clear()
    import sys # pylint: disable=import-outside-toplevel
    sys.modules["faults"]._BY_NAME["bad"] = Bad # pylint: disable=protected-access
    from arras.module import Module # pylint: disable=import-outside-toplevel
    oclass = Module.find("faults").register_class("bad")
    oclass.publish("SAIFI", "double")
    Bad.FAIL = fail
    glm = 'object bad { name "b"; }\nclass customer { bool customer_interrupted; }\n' \
        'object customer { name "c"; groupid "C"; }\n' + _metrics("SAIFI", "groupid=C").replace('"pm"', '"b"')
    runner = helpers.run(glm)
    assert runner.returncode == exitcodes.INIERR
    assert f"init_metrics(obj=2;rm): {error}" in runner.stderr[-2]
