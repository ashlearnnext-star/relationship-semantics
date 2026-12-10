> **Superseded.** This summary predates the executed MetricFlow run. It includes M4 in the predicted profiles and reports 36 of 36 and 0 of 36. The paper (Sect. 6.3) reports named-product disagreement on 18 of 36 queries (12 predicted on the 30 queries without M4, 6 executed on M4) and 36 of 36 with the flattening converter; see results/mf-summary.md and results/v2/. results/rq3_results.json is kept as the record of this earlier run.

# RQ3 results (run 9 Dec 2026, AWS EC2 t3.large; code/rq3.py, reusing rq1.py and rq2.py)

## Part A: do tools agree once the semantics are explicit?

Five tool profiles, each mapping a model to one interpretation from RQ1, either from documented defaults or from
explicit vocabulary statements translated into the tool's own settings. (Profiles follow the documentation listed
in plan.md; each default must be re-checked against the live page before the paper cites it.)

| Scenario | Profiles (J/A/E) | Unsupported | Queries with disagreement (of 36) |
|---|---|---|---|
| Documented defaults | Tableau, Power BI, MetricFlow: left/safe/needed; Looker: left/flat/needed (relationship defaults to many_to_one, so no symmetric aggregates on an undeclared fan-out join); flattening converter: inner/flat/all | none | **36** |
| Explicit: Retain + GrainSafe | all four tools left/safe/needed | flattening converter (one flat table cannot aggregate measures at different grains) | **0** |
| Explicit: Drop + GrainSafe | Tableau ("All records match"), Power BI ("Assume referential integrity"), Looker (`type: inner`): inner/safe/needed | MetricFlow (chooses left joins itself; no inner-join setting); flattening converter | **0** |

Reading: with defaults, every query differs between at least two tools. With the semantics stated, every tool that
can express them returns identical values on all 36 queries, and a tool that cannot express a statement can say so
instead of silently using its own default.

## Part B: validation

1. **Shapes generated from the vocabulary** (rq3_generated_shapes.ttl; Retain gives sh:Warning for missing keys,
   Drop would give sh:Info) find exactly the same violations as the hand-written RQ2 shapes: 213 and 226 missing
   keys (Warning), 25 orphan keys, 10 duplicated customer keys and 1 duplicated store key (Violation).
2. **Conforming data** (SF1 restricted to rows with all keys present; 17,797 store_returns rows with a missing
   key also removed):
   - With grain-safe aggregation, inner and outer joins now agree on all 36 queries (needed or all joins).
   - Flat aggregation still differs from grain-safe on 18 of 36 queries, and flat inner vs flat outer still
     differ on 6: all six are M6 net sales (one per grouping). 8,425 customers have sales but no returns. In
     the flat chasm join through customer an inner join drops all their sales rows, so net sales fall from
     9.228 bn to 8.963 bn (-2.9%). M5 returns is unaffected, because the extra outer-join rows carry NULL return
     amounts. This is valid data, so no shape flags it: the gap comes from the model, not from data quality.
   - So validation removes the join-type ambiguity (R1, R5, R6) but not fan-out (R2): fan-out is structural and
     needs the stated aggregation semantics.
