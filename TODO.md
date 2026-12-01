# Package

- [x] Create the repository from `arras-energy/arras-module-template` and run `.github/new_module.py`
- [ ] Create the `approved` and `priority: *` labels and enable GitHub Pages (source: GitHub Actions)
- [ ] `DESIGN.md`: purpose and the module's decisions (group 16 written; to be agreed)
- [x] Class validation against gridlabd's source: 0 differences (`src/reliability/_validate/README.md`)
- [x] Data dictionary `DATAMODEL.json` and its Mermaid diagrams `DATAMODEL.md`, maintained by `.github/datamodel.py` (decision 1.9, #3)
- [ ] First release (`YEAR.MONTH.0`)

# Module

- [x] The classes `metrics`, `eventgen`, `cost` and the module's globals (`src/reliability/`)
- [x] Every gridlabd autotest of `module/reliability/autotest/` ported, or listed as not ported with the reason (`src/reliability/_test/data/README.md`)
- [ ] Port the remaining autotests once `arras-powerflow` ports faults: `create_fault`, `fix_fault`, `clear_fault` on links (the contract of `DESIGN.md` 16.2), `customer_interrupted` set by the solution, and a `fault_check` that accepts a reliability `eventgen` (needs a change in `arras-energy/arras-powerflow`)
- [ ] Deltamode (`enable_subsecond_models`, the module's deltamode functions), when `arras` supports deltamode
