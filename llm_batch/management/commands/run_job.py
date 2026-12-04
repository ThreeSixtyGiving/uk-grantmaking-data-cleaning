import json

from django.core.management.base import BaseCommand, CommandError

from llm_batch import services
from llm_batch.models import Prompt


class Command(BaseCommand):
    help = "Send a one-off job for a prompt and store the JSON response."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prompt", required=True, help="Name of the prompt to run."
        )
        parser.add_argument(
            "--input",
            required=True,
            help="JSON object with the input data used to render the prompt template.",
        )
        parser.add_argument(
            "--prompt-text", help="Explicit prompt text (overrides the template)."
        )

    def handle(self, *args, **options):
        try:
            prompt = Prompt.objects.get(name=options["prompt"])
        except Prompt.DoesNotExist as exc:
            raise CommandError(f"Prompt '{options['prompt']}' does not exist.") from exc
        try:
            input_data = json.loads(options["input"])
        except json.JSONDecodeError as exc:
            raise CommandError(f"Invalid JSON for --input: {exc}") from exc
        job = services.run_job(
            prompt, input_data, prompt_text=options["prompt_text"] or ""
        )
        self.stdout.write(f"Job {job.pk}: {job.status}")
        if job.error:
            self.stderr.write(job.error)
