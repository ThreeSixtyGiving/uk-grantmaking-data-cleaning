from django.core.management.base import BaseCommand, CommandError

from llm_batch import services
from llm_batch.models import Job, Prompt


class Command(BaseCommand):
    help = (
        "Build a batch file from a prompt's pending jobs and submit it to the provider."
    )

    def add_arguments(self, parser):
        parser.add_argument("--prompt", required=True, help="Name of the prompt.")
        parser.add_argument(
            "--job-ids",
            help="Comma-separated job IDs to include. Defaults to all pending jobs.",
        )

    def handle(self, *args, **options):
        try:
            prompt = Prompt.objects.get(name=options["prompt"])
        except Prompt.DoesNotExist as exc:
            raise CommandError(f"Prompt '{options['prompt']}' does not exist.") from exc
        jobs = prompt.jobs.all()
        if options["job_ids"]:
            ids = [int(pk) for pk in options["job_ids"].split(",")]
            jobs = jobs.filter(pk__in=ids)
        else:
            jobs = jobs.filter(status=Job.Status.PENDING)
        batch = services.build_batch(prompt, jobs)
        batch = services.submit_batch(batch)
        self.stdout.write(
            f"Batch {batch.pk} submitted to provider as {batch.provider_batch_id} "
            f"(status={batch.status})"
        )
