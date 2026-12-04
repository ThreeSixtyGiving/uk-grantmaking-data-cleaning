"""Background tasks (``django.tasks``).

The default immediate backend runs them inline; configure a persistent
``TASK_BACKEND`` (e.g. the database backend) in production.
"""

from django.tasks import task

from . import services
from .models import Batch, Prompt


@task
def poll_batch_task(batch_id):
    """Poll a single batch for updates from the provider."""
    return services.poll_batch(Batch.objects.get(pk=batch_id))


@task
def poll_pending_batches_task():
    """Poll all submitted, non-terminal batches."""
    return services.poll_pending_batches()


@task
def run_job_task(prompt_id, input_data):
    """Run a one-off job for a prompt."""
    return services.run_job(Prompt.objects.get(pk=prompt_id), input_data)
