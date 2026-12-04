"""Business logic for defining prompts, running one-off jobs, and managing batches."""

import json
import logging
from collections.abc import Iterable
from string import Formatter

from django.core.files.base import ContentFile
from django.utils import timezone

from .models import Batch, Job, Prompt, ProviderFile

logger = logging.getLogger(__name__)


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render_prompt(prompt: Prompt, input_data: dict) -> str:
    """Render the prompt template with the given input data."""
    return Formatter().vformat(prompt.prompt_template, (), _SafeDict(input_data or {}))


def build_messages(prompt: Prompt, job: Job) -> list[dict]:
    """Build the chat messages for a job, referencing any files attached to it."""
    content: list[dict] = [{"type": "text", "text": job.rendered_prompt}]
    for provider_file in job.files.all():
        if provider_file.provider_file_id:
            content.append({"type": "file", "file_id": provider_file.provider_file_id})
    messages = []
    if prompt.system_prompt:
        messages.append({"role": "system", "content": prompt.system_prompt})
    messages.append({"role": "user", "content": content})
    return messages


def create_prompt(
    name,
    prompt_template,
    response_schema,
    description="",
    system_prompt="",
    provider="",
    model="",
) -> Prompt:
    """Create a prompt definition."""
    return Prompt.objects.create(
        name=name,
        description=description,
        prompt_template=prompt_template,
        response_schema=response_schema,
        system_prompt=system_prompt,
        provider=provider,
        model=model,
    )


def upload_file(job: Job, file, name=None) -> ProviderFile:
    """Upload a file to the provider's library and attach it to the job."""
    provider = job.prompt.get_provider()
    provider_file = ProviderFile.objects.create(
        name=name or getattr(file, "name", "file"),
        file=file,
        provider=provider.name,
    )
    info = provider.upload_file(
        provider_file.file.file.read(), provider_file.name, purpose="ocr"
    )
    provider_file.provider_file_id = info.file_id
    provider_file.uploaded_at = timezone.now()
    provider_file.save(update_fields=["provider_file_id", "uploaded_at"])
    job.files.add(provider_file)
    return provider_file


def run_job(
    prompt: Prompt, input_data: dict, prompt_text: str = "", files: Iterable = ()
) -> Job:
    """Send a one-off job for a prompt and store the parsed JSON response.

    ``files`` is an optional iterable of file objects to upload to the provider's
    library and attach to the job before sending.
    """
    rendered = prompt_text or render_prompt(prompt, input_data)
    job = Job.objects.create(
        prompt=prompt, input_data=input_data, rendered_prompt=rendered
    )
    for file in files:
        upload_file(job, file)
    provider = prompt.get_provider()
    try:
        response = provider.chat(
            model=prompt.get_model(),
            messages=build_messages(prompt, job),
            response_schema=prompt.response_schema,
        )
    except Exception as exc:
        logger.exception("One-off job %s failed", job.pk)
        job.status = Job.Status.FAILED
        job.error = str(exc)
        job.save(update_fields=["status", "error", "updated_at"])
        return job
    job.status = Job.Status.COMPLETED
    job.response = response
    job.save(update_fields=["status", "response", "updated_at"])
    return job


def build_batch(prompt: Prompt, jobs: Iterable[Job]) -> Batch:
    """Produce the JSONL batch file for the given jobs and store a Batch record."""
    jobs = list(jobs)
    if not jobs:
        raise ValueError("Cannot build a batch with no jobs.")
    lines = []
    for job in jobs:
        body = {
            "model": prompt.get_model(),
            "messages": build_messages(prompt, job),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "schema": prompt.response_schema,
                    "strict": True,
                },
            },
        }
        lines.append(json.dumps({"custom_id": f"job-{job.pk}", "body": body}))
    batch = Batch.objects.create(prompt=prompt)
    batch.input_file.save(
        f"batch-{batch.pk}.jsonl", ContentFile("\n".join(lines) + "\n"), save=True
    )
    job_ids = [j.pk for j in jobs]
    Job.objects.filter(pk__in=job_ids).update(batch=batch, status=Job.Status.SUBMITTED)
    return batch


def submit_batch(batch: Batch) -> Batch:
    """Upload the batch file to the provider and create the batch job."""
    if batch.status != Batch.Status.PENDING:
        raise ValueError(f"Batch {batch.pk} is not pending (status={batch.status}).")
    provider = batch.prompt.get_provider()
    batch.input_file.open("rb")
    try:
        file_info = provider.upload_file(
            batch.input_file, batch.input_file.name, purpose="batch"
        )
    finally:
        batch.input_file.close()
    batch.provider_input_file_id = file_info.file_id
    info = provider.create_batch(
        file_info.file_id,
        metadata={"prompt": batch.prompt.name, "batch_pk": str(batch.pk)},
    )
    batch.provider_batch_id = info.batch_id
    batch.status = _map_provider_status(info.status, batch.status)
    batch.error = info.error
    batch.save(
        update_fields=["provider_input_file_id", "provider_batch_id", "status", "error"]
    )
    return batch


def poll_batch(batch: Batch) -> Batch:
    """Refresh a batch's status from the provider; on completion, store the responses."""
    if batch.is_terminal():
        return batch
    provider = batch.prompt.get_provider()
    info = provider.get_batch(batch.provider_batch_id)
    batch.status = _map_provider_status(info.status, batch.status)
    batch.error = info.error
    if batch.status == Batch.Status.COMPLETED and info.output_file_id:
        _store_batch_results(batch, provider, info.output_file_id)
        batch.mark_completed()
    batch.save()
    return batch


def poll_pending_batches() -> list[Batch]:
    """Poll every non-terminal batch that has been submitted to a provider."""
    batches = Batch.objects.filter(
        status__in=[Batch.Status.VALIDATING, Batch.Status.IN_PROGRESS]
    )
    return [poll_batch(batch) for batch in batches]


def _store_batch_results(batch: Batch, provider, output_file_id: str) -> None:
    content = provider.download_file(output_file_id)
    results = provider.parse_batch_results(content)
    jobs = {f"job-{j.pk}": j for j in batch.jobs.all()}
    for result in results:
        job = jobs.get(result.custom_id)
        if job is None:
            logger.warning(
                "Batch %s: no job for custom_id %s", batch.pk, result.custom_id
            )
            continue
        if result.error:
            job.status = Job.Status.FAILED
            job.error = result.error
        else:
            job.status = Job.Status.COMPLETED
            job.response = result.response
        job.save(update_fields=["status", "response", "error", "updated_at"])


def _map_provider_status(provider_status: str, current: str) -> str:
    status = (provider_status or "").upper()
    mapping = {
        "SUCCEEDED": Batch.Status.COMPLETED,
        "COMPLETED": Batch.Status.COMPLETED,
        "FAILED": Batch.Status.FAILED,
        "CANCELLED": Batch.Status.CANCELLED,
        "EXPIRED": Batch.Status.EXPIRED,
        "TIMEOUT": Batch.Status.FAILED,
        "VALIDATING": Batch.Status.VALIDATING,
        "IN_PROGRESS": Batch.Status.IN_PROGRESS,
        "QUEUED": Batch.Status.VALIDATING,
        "RUNNING": Batch.Status.IN_PROGRESS,
    }
    return mapping.get(status, current)
