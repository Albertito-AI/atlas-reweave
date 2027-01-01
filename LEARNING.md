# When a correct answer becomes unusable

A planning tool recommends one third of each of two components. The arithmetic checks out. The factory then changes its rule and accepts whole components only. Which work can the tool retain, and which decisions must it revisit?

## Solve before you inspect the cache

The [recorded benchmark](docs/BENCHMARK.md) uses the equations 2x + y = a and x − y = b. Eliminate y to obtain x = (a + b)/3 and y = (a − 2b)/3.

| Inputs (a, b) | Candidate (x, y) | Exact rational solutions allowed | Whole numbers required |
| --- | --- | --- | --- |
| (5, 1) | (2, 1) | Accept | Accept |
| (1, 0) | (1/3, 1/3) | Accept | Reject |

Substitution gives 2/3 + 1/3 = 1 and 1/3 − 1/3 = 0 in the second row. The stored fractions still solve both equations. The new restriction changes their suitability for the plan. Reweave can keep the candidate, reassess it and withhold a dependent report that needs both rows.

## Account for every call

In the [machine-readable record](evidence/benchmark.json), sixteen ordered requests produced matching decisions across three strategies. Without a cache, both the producer and the verifier ran sixteen times. A persistent cache that included policy in its key made seven calls of each kind. Reweave made five producer calls and seven verifier calls.

Locate the four requests in the policy-change phase. They concern two distinct candidates. The persistent comparison cache repeats both calculations and both checks. Reweave repeats only the two checks. That one phase accounts for the difference of two producer calls. A separate check found that the dependent result became `blocked` and could no longer be exported.

## Predict the next result

1. Keep the whole-number rule and change the inputs to (7, 2). What should be generated and accepted?
2. Retain those inputs but replace the solver and change its declared revision. Can agreement on the answer justify skipping the new solver?
3. Can a report include both original rows simply because an earlier policy accepted them?

## Worked answers

1. This is new input. Calculate (3, 1), verify that 6 + 1 = 7 and 3 − 1 = 2, then accept it. A duplicate request with unchanged dependencies can reuse the decision.
2. The new producer has a distinct work identity. Run it and check the candidate. Numerical agreement alone says nothing about which implementation produced the saved result.
3. The second row fails the current policy. The dependent report must remain unavailable while that parent is rejected. An earlier receipt is historical evidence.

For a local replay after installation, call `reweave.benchmark.run_benchmark()` in Python. The [verification record](docs/VERIFICATION.md) explains the environment and limits. These were deterministic software callbacks. The difference in call counts cannot be converted into time, money or model quality without separate measurements.
