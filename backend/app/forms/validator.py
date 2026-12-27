from __future__ import annotations

from typing import List

from app.schemas.forms import FormFieldInput, MatchedFieldAction


def validate_fill_actions(
    fields: List[FormFieldInput],
    actions: List[MatchedFieldAction],
) -> List[MatchedFieldAction]:
    """Validate proposed autofill values against HTML constraints (maxlength, numeric, etc.)."""
    field_map = {f.field_id: f for f in fields}
    out: List[MatchedFieldAction] = []

    for action in actions:
        field = field_map.get(action.field_id)
        if action.status == "fill" and field and action.value:
            # Truncate warning if maxlength exceeded
            if field.max_length and field.max_length > 0 and len(action.value) > field.max_length:
                action.warning = (
                    f"Value trimmed from {len(action.value)} to {field.max_length} characters "
                    f"to fit field limit."
                )
                action.value = action.value[: field.max_length]

            # Check numeric field contains digits
            if field.input_type == "number":
                cleaned = "".join(ch for ch in action.value if ch.isdigit() or ch == ".")
                if cleaned:
                    action.value = cleaned
                else:
                    action.status = "uncertain"
                    action.warning = f"Field expects a number, but profile value is '{action.value}'."

        out.append(action)
    return out
