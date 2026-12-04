from django.db import models
from django.utils import timezone

from . import conf


class Prompt(models.Model):
    """A reusable prompt definition: template, JSON response schema, provider settings."""

    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    provider = models.CharField(
        max_length=255,
        blank=True,
        help_text="Dotted path to a BaseProvider subclass. Defaults to LLM_BATCH_PROVIDER.",
    )
    model = models.CharField(
        max_length=255,
        blank=True,
        help_text="Model to use. Defaults to LLM_BATCH_MODEL.",
    )
    system_prompt = models.TextField(blank=True)
    prompt_template = models.TextField(
        help_text="Prompt template; ``{placeholders}`` are filled from the job's input data.",
    )
    response_schema = models.JSONField(
        help_text="JSON schema the LLM must conform its response to."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def get_provider(self):
        """Return an instantiated provider for this prompt."""
        from .providers import get_provider

        return get_provider(self.provider or None)

    def get_model(self):
        return self.model or conf.get_setting("LLM_BATCH_MODEL")


class ProviderFile(models.Model):
    """A file uploaded to the AI provider's file library."""

    name = models.CharField(max_length=255)
    file = models.FileField(upload_to="llm_batch/files/")
    provider = models.CharField(max_length=100, default="mistral")
    provider_file_id = models.CharField(max_length=255, blank=True)
    purpose = models.CharField(max_length=50, default="batch")
    uploaded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.provider_file_id or 'not uploaded'})"


class Job(models.Model):
    """A single filled-in prompt sent (or to be sent) to the provider, with any files."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUBMITTED = "submitted", "Submitted"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    prompt = models.ForeignKey(Prompt, related_name="jobs", on_delete=models.CASCADE)
    input_data = models.JSONField(
        default=dict, help_text="Values used to render the prompt."
    )
    rendered_prompt = models.TextField(help_text="The prompt text sent to the LLM.")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    response = models.JSONField(
        null=True, blank=True, help_text="Parsed JSON response."
    )
    error = models.TextField(blank=True)
    batch = models.ForeignKey(
        "Batch", null=True, blank=True, related_name="jobs", on_delete=models.SET_NULL
    )
    files = models.ManyToManyField(ProviderFile, blank=True, related_name="jobs")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Job {self.pk} ({self.prompt.name}, {self.status})"


class Batch(models.Model):
    """A batch submitted to the provider's batch API for one prompt definition."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending (not yet submitted)"
        VALIDATING = "VALIDATING", "Validating"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    TERMINAL_STATUSES = {
        Status.COMPLETED,
        Status.FAILED,
        Status.CANCELLED,
        Status.EXPIRED,
    }

    prompt = models.ForeignKey(Prompt, related_name="batches", on_delete=models.CASCADE)
    provider_batch_id = models.CharField(max_length=255, blank=True, db_index=True)
    input_file = models.FileField(upload_to="llm_batch/batches/")
    provider_input_file_id = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Batch {self.pk} ({self.prompt.name}, {self.status})"

    def is_terminal(self):
        return self.status in self.TERMINAL_STATUSES

    def mark_completed(self):
        self.completed_at = timezone.now()
