from django.core.management.base import BaseCommand

from llm_batch import services
from llm_batch.models import Batch


class Command(BaseCommand):
    help = "Check the provider for updates on all submitted, non-terminal batches."

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-id",
            type=int,
            help="Only poll this batch. Defaults to all pollable batches.",
        )

    def handle(self, *args, **options):
        if options["batch_id"]:
            batches = [services.poll_batch(Batch.objects.get(pk=options["batch_id"]))]
        else:
            batches = services.poll_pending_batches()
        for batch in batches:
            self.stdout.write(f"Batch {batch.pk}: {batch.status}")
            if batch.error:
                self.stderr.write(batch.error)
