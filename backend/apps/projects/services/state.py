"""'Current' project state: baseline facts of the first version overlaid with APPROVED changes only."""
from apps.changes.models import Change
from apps.projects.models import DocumentVersion, VersionFact


def current_state(project):
    first = DocumentVersion.objects.filter(project=project).order_by("version_number").first()
    state = {}
    if first:
        for fact in VersionFact.objects.filter(version=first):
            state[fact.key] = {
                "key": fact.key, "label": fact.label, "value": fact.value,
                "source": f"baseline v{first.version_number}", "change_id": None,
            }
    approved = Change.objects.filter(project=project, status=Change.Status.APPROVED).order_by("decided_at", "created_at")
    for change in approved:  # later approvals override earlier ones
        if change.change_type == Change.ChangeType.REMOVED:
            state.pop(change.field_key, None)
            continue
        state[change.field_key] = {
            "key": change.field_key, "label": change.field_label, "value": change.new_value,
            "source": "approved change", "change_id": str(change.id),
        }
    return sorted(state.values(), key=lambda item: item["label"])
