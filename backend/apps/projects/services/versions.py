import hashlib

from django.db import transaction
from django.db.models import Max

from apps.audit.models import record
from apps.projects.models import DocumentVersion, Project, VersionFact
from apps.projects.services.parsing import extract_facts, extract_text
from apps.tenancy.services import get_org_settings


def create_version(*, project, user, uploaded_file, request=None):
    """Validate + store a new immutable version. Locks the project row so version numbers never collide."""
    org = project.org
    text, mime, size = extract_text(uploaded_file, get_org_settings(org).max_upload_kb)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()

    with transaction.atomic():
        Project.objects.select_for_update().get(pk=project.pk)
        last = DocumentVersion.objects.filter(project=project).aggregate(m=Max("version_number"))["m"] or 0
        version = DocumentVersion.objects.create(
            org=org,
            project=project,
            version_number=last + 1,
            original_filename=getattr(uploaded_file, "name", "upload")[:255],
            mime_type=mime,
            size_bytes=size,
            content_text=text,
            content_sha256=sha,
            uploaded_by=user,
        )
        VersionFact.objects.bulk_create(
            [VersionFact(org=org, version=version, key=k, label=l, value=v) for k, l, v in extract_facts(text)]
        )
        record(org=org, actor=user, action="version.uploaded", entity=version,
               metadata={"project": project.code, "version_number": version.version_number}, request=request)
    return version
