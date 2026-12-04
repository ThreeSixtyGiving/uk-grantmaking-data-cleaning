import djclick as click
import requests_cache
from django.core.files.base import ContentFile
from django.utils.timezone import now

from llm_batch.models import Prompt
from llm_batch.services import run_job
from ukgrantmaking.models.funder import Funder
from ukgrantmaking.models.funder_year import FunderYear
from ukgrantmaking.tasks.schema import PROMPT_DEFAULTS, PROMPT_NAME, FinancialAccount


@click.group(invoke_without_command=False)
def main():
    pass


@main.command()
@click.argument("org_id")
@click.option(
    "--financial-year-end",
    help="The end date of the financial year (YYYY-MM-DD). Uses the latest year if not provided",
    default=None,
)
def process_account(org_id: str, financial_year_end: str | None = None):
    click.echo(f"Processing account for organisation ID: {org_id}")
    if not org_id.startswith("GB-CHC-"):
        click.echo("Invalid organisation ID")
        return
    click.echo(f"Financial year end: {financial_year_end}")
    funder = Funder.objects.get(org_id=org_id)
    click.echo(f"Retrieved funder: {funder.name}")
    if financial_year_end is None:
        click.echo("No financial year end provided, using the current year")
        if funder.current_year is None:
            click.echo("No current year available for this funder")
            return
        fy = funder.current_year.funder_years.order_by("-financial_year_end").first()
    else:
        fy = FunderYear.objects.filter(
            funder_financial_year__funder=funder, financial_year_end=financial_year_end
        ).first()
    if fy is None:
        click.echo("No financial year found for the given criteria")
    else:
        click.echo(f"Retrieved financial year ending: {fy.financial_year_end}")

    prompt, created = Prompt.objects.update_or_create(
        defaults={
            **PROMPT_DEFAULTS,
            "response_schema": FinancialAccount.model_json_schema(),
            "updated_at": now(),
        },
        create_defaults={"created_at": now()},
        name=PROMPT_NAME,
    )
    click.echo(f"Prompt {'created' if created else 'updated'}: {prompt.name}")

    # Get the Annual Accounts PDF for the funder
    account_pdf_url = "https://ccew.dkane.net/charity/{}/accounts/{}".format(
        funder.org_id.replace("GB-CHC-", ""),
        fy.financial_year_end,
    )
    s = requests_cache.CachedSession("http_cache")
    s.headers.update({"User-Agent": "uk-grantmaking-data-cleaning/1.0"})
    r = s.get(account_pdf_url, allow_redirects=True)
    r.raise_for_status()
    click.echo("Successfully retrieved accounts PDF")

    # create a file-like object from the PDF content. This must have a name
    pdf_file = ContentFile(
        r.content,
        name=f"{funder.org_id}-accounts-{fy.financial_year_end}.pdf",
    )

    run_job(
        prompt=prompt,
        input_data={
            "organisation_name": funder.name,
            "financial_year_end": fy.financial_year_end.isoformat(),
        },
        files=[pdf_file],
    )
