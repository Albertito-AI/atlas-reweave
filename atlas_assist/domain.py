"""Plan Reweave reviews from supplied observations. No store or callbacks."""

from graphlib import CycleError, TopologicalSorter

DESCRIPTION = (
    "Trace which Reweave descendants need review after a work or judgement "
    "change. Use unique work aliases and observed states. No acceptance, "
    "execution or access to stored evidence."
)
_KEY = {"type": "string", "minLength": 1, "maxLength": 64}
SCHEMA = {
    "type": "object", "required": ["works"], "additionalProperties": False,
    "properties": {
        "works": {
            "type": "array", "minItems": 1, "maxItems": 128,
            "items": {
                "type": "object", "required": ["key", "parents", "state"],
                "additionalProperties": False,
                "properties": {
                    "key": _KEY,
                    "parents": {"type": "array", "maxItems": 32, "items": _KEY},
                    "state": {"type": "string", "enum": [
                        "accepted", "accepted_new_judgement", "policy_changed",
                        "check_interrupted", "work_changed", "stale",
                        "missing", "corrupt", "rejected",
                    ]},
                },
            },
        },
    },
}
EXAMPLE = {
    "works": [
        {"key": "report", "parents": ["summary"], "state": "accepted"},
        {"key": "summary", "parents": ["source"], "state": "accepted"},
        {"key": "source", "parents": [], "state": "accepted_new_judgement"},
    ]
}
_DIRECT = {
    "accepted": "no_change_reported",
    "accepted_new_judgement": "judgement_changed",
    "policy_changed": "recheck_saved_work",
    "check_interrupted": "retry_check_on_saved_work",
    "work_changed": "plan_new_work_key",
    "stale": "review_stale_identity",
    "rejected": "review_rejection",
    "missing": "locate_missing_evidence",
    "corrupt": "investigate_integrity",
}


def analyse(data: dict) -> dict:
    works = {item["key"]: item for item in data["works"]}
    if len(works) != len(data["works"]):
        raise ValueError("Each key must denote one work record.")
    graph = TopologicalSorter()
    for key, item in works.items():
        parents = item["parents"]
        if len(set(parents)) != len(parents):
            raise ValueError("Repeated parent in one record.")
        graph.add(key, *parents)
    try:
        order = list(graph.static_order())
    except CycleError:
        raise ValueError("Resolve cyclic dependencies before planning review.") from None

    actions = {}
    plan = []
    for key in order:
        item = works.get(key, {"state": "missing", "parents": []})
        state = item["state"]
        parents = item["parents"]
        unresolved = [p for p in parents if actions[p] not in
                      ("no_change_reported", "judgement_changed")]
        changed = any(actions[p] == "judgement_changed" for p in parents)
        # Keep the local observation even if upstream work must be resolved
        # first. Never infer a new accepted decision from a historical receipt.
        if unresolved:
            action = "hold_for_parents"
        elif changed and state in ("accepted", "accepted_new_judgement"):
            action = "recheck_parent_judgements"
        else:
            action = _DIRECT[state]
        actions[key] = action
        plan.append({"key": key, "state": state, "action": action,
                     "unresolved_parent_count": len(unresolved),
                     "first_unresolved": unresolved[:3]})
    return {
        "review_order": plan,
        "held_descendants": sum(row["action"] == "hold_for_parents" for row in plan),
        "next": "Resolve upstream observations first. Revalidate the closure with the engine before use.",
    }
