"""The one action table: (kind, reason) -> action type."""

ACTIONS = (
    ("item", "seed", "change"),
    ("item", "where-used", "revise-assess"),
    ("item", "where-used-interchangeable", "review"),
    ("document", "specifies", "review-update"),
    ("document", "references", "review-update"),
    ("label", "labels", "review-artwork"),
    ("validation", "verifies", "assess-revalidation"),
    ("process", "uses", "assess-process"),
    ("process", "produces", "assess-process"),
    ("any", "seed", "change"),  # a changed document, label, process or validation
)

_LOOKUP = {(k, r): a for k, r, a in ACTIONS}


def action_for(kind, reason):
    action = _LOOKUP.get((kind, reason)) or _LOOKUP.get(("any", reason))
    if action is None:
        raise ValueError(f"no action for kind {kind} and reason {reason}")
    return action
