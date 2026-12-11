# wise-eda

See `SKILL.md` for the full workflow. Read it before any hardware design task.

Quick start:

```bash
python scripts/netcheck.py design/netlist.csv -o design/netcheck-report.md
python scripts/bomcheck.py design/bom.csv --boards 5 --smt standard
```

Hard rules: no gate skipping (G0→G5), label every unverified number as ESTIMATE,
never fabricate a footprint, run all four checks (ERC / DRC / netcheck / bomcheck)
before saying a board is ready to order.