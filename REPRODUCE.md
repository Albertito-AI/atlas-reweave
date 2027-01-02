# Reweave · Reproducibility exercise

**A parent step changes after a downstream result was accepted. Which work needs another review?**

Use the [2 January 2027 source snapshot](https://github.com/Albertito-AI/atlas-reweave/tree/be8204f4451ada502fa50e75d8b986fc31562b57). Write down your decision and the passage or value on which it depends before opening the guide.

<details>
<summary>Review the reasoning</summary>

Draw the dependency chain, replace one input, and list the descendants whose recorded basis is now stale. Preserve independent results.

**Boundary of the conclusion**
Do not infer acceptance from a successful replay.

</details>

## Find the evidence

- [README.md](https://github.com/Albertito-AI/atlas-reweave/blob/be8204f4451ada502fa50e75d8b986fc31562b57/README.md)
- [docs/ARCHITECTURE.md](https://github.com/Albertito-AI/atlas-reweave/blob/be8204f4451ada502fa50e75d8b986fc31562b57/docs/ARCHITECTURE.md)
- [docs/VERIFICATION.md](https://github.com/Albertito-AI/atlas-reweave/blob/be8204f4451ada502fa50e75d8b986fc31562b57/docs/VERIFICATION.md)
- [docs/MCP.md](https://github.com/Albertito-AI/atlas-reweave/blob/be8204f4451ada502fa50e75d8b986fc31562b57/docs/MCP.md)

## Compare the workflow

Repeat a deterministic calculation, change the review rule, then change a source input.

Use [DVC repro](https://dvc.org/doc/command-reference/repro) as the reference point. Keep inputs and scoring criteria fixed. Record errors before comparing elapsed times.

- **Measure** Actual executions, unnecessary recomputations and stale accepted results.
- **Scope** Model acceptance and computation as distinct steps on both sides.

This is a comparison design. It makes no claim of superiority.

## Check a local copy

The following command checks the selected bytes at the linked revision from the repository root using GNU coreutils. It reads local files only. If a file differs, check the revision and line endings before relying on it. A later revision may legitimately differ.

```sh
sha256sum --check <<'DIGESTS'
cbaa958c4566adc9dcc26ff10bea6ce60878f0c16d29b4b0f17edb85136a0d4f  README.md
38a20b21a9542b64aa45c8d42fc2838c9f855e09b344fd02a5ab57b587d1497b  docs/ARCHITECTURE.md
1058a6891cc2ee4cc8db6ee64d629c4dbaee2ae66e564e34dc33c03cdff12142  docs/VERIFICATION.md
08080d55618e681036514ec09d04e351cf3f45e464ea6da586785b13f1fe7f96  docs/MCP.md
DIGESTS
```

These digests check the selected files. They cannot establish the correctness of a decision. Keep your source revision, evidence, decision and any unresolved issue together.
