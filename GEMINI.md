# wise-eda

This directory is an Agent Skill for hardware design (schematic → PCB → order).

Load `SKILL.md` first. It defines six gates and the exit criteria for each.
Reference documents live in `references/`, deterministic checks in `scripts/`.

```bash
python scripts/netcheck.py design/netlist.csv -o design/netcheck-report.md
python scripts/bomcheck.py design/bom.csv --boards 5 --smt economic
```

Constraints: never skip a gate, mark unverified numbers as ESTIMATE, never use a
footprint whose name contains "Mockup" for fabrication.