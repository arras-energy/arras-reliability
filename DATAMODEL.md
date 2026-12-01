# `reliability` data model

Classes of the `reliability` module and their published properties, generated from `DATAMODEL.json` by `.github/datamodel.py`; don't edit this file, run `python3 .github/datamodel.py` instead.

Members are `type name [unit]`; an `object` property shows the class it refers to as `object~class~` when it refers to one class. Solid arrows are published inheritance (gridlabd `PT_INHERIT`): the class has its parent's properties. Dotted arrows are `object` properties that refer to another class of the module shown in the same diagram, labeled with the names of those properties. A parent class shown without members is drawn in full in another diagram. `DATAMODEL.json` has the keywords, flags, defaults, and descriptions.

## Overview

All the classes, with inheritance and references, without their members.

```mermaid
classDiagram
    direction LR
    class metrics
    class eventgen
    class cost
```

## Classes

The classes with their published properties.

```mermaid
classDiagram
    direction LR
    class metrics {
        char1024 report_file
        char1024 customer_group
        object~powerflow.power_metrics~ module_metrics_object
        char1024 metrics_of_interest
        double metric_interval [s]
        double report_interval [s]
    }
    class eventgen {
        char1024 target_group
        char256 fault_type
        enumeration failure_dist
        enumeration restoration_dist
        double failure_dist_param_1
        double failure_dist_param_2
        double restoration_dist_param_1
        double restoration_dist_param_2
        char1024 manual_outages
        double max_outage_length [s]
        int32 max_simultaneous_faults
        char256 controlled_switch
        int32 switch_state
        char1024 external_fault_event
        bool use_external_faults
    }
    class cost {
        double total [$]
        set type
    }
```
