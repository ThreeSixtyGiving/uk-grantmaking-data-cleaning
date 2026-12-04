from pydantic import BaseModel, Field

PROMPT_NAME = "Grantmaker financial data check"

PROMPT_DEFAULTS = {
    "description": "A process that checks financial data found in a financial account",
    "system_prompt": """You are a UK charity financial analyst, looking at Annual Accounts for UK grantmakers. You need to extract data from the current and previous financial year for a small number of data points. These figures may be found in the statement of financial activities, the balance sheet or in the notes to the accounts.

You should extract all figures in exact numbers, taking into account where the accounts may be presented as multiples. For example, if an account presents figures as £000s then a value of 352.2 should be recorded as 352200. The currency (usually GBP) should also be recorded.""",
    "prompt_template": """Accounts for {organisation_name}, financial year ending {financial_year_end}""",
}


class FinancialItems(BaseModel):
    income: int = Field(
        title="Total income",
        description="The total incoming resources of the organisation, as stated in the statement of financial activities (SOFA)",
    )
    income_investment: int = Field(
        title="Investment income",
        description="Income from investments",
    )
    spending: int = Field(
        title="Total spending",
        description="The total resources expended by the organisation, as stated in the statement of financial activities (SOFA)",
    )
    spending_investment: int = Field(
        title="Spending on investment management",
        description="Amount spent on managing investments",
    )
    spending_charitable: int = Field(
        title="Charitable spending",
        description="Amount spent on charitable activities",
    )
    spending_grant_making_individuals: int = Field(
        title="Grant making to individuals",
        description="Amount spent on grants to individuals",
    )
    spending_grant_making_institutions_charitable: int | None = Field(
        title="Grant making to charitable institutions",
        description="Amount spent on grants to charitable institutions",
    )
    spending_grant_making_institutions_noncharitable: int | None = Field(
        title="Grant making to non-charitable institutions",
        description="Amount spent on grants to non-charitable institutions",
    )
    spending_grant_making_institutions_unknown: int | None = Field(
        title="Grant making to unknown institutions",
        description="Amount spent on grants to institutions of unknown status",
    )
    spending_grant_making_institutions: int = Field(
        title="Total grant making to institutions",
        description="Amount spent on main grants to institutions. If charitable, non-charitable, or unknown categories are provided then it should equal the sum of them.",
    )
    total_net_assets: int = Field(
        title="Total net assets",
        description="The total net assets of the organisation",
    )
    funds: int = Field(
        title="Total funds",
        description="The total funds held by the organisation",
    )
    funds_endowment: int = Field(
        title="Endowment funds",
        description="The portion of funds that are endowments",
    )
    funds_restricted: int = Field(
        title="Restricted funds",
        description="The portion of funds that are restricted",
    )
    funds_unrestricted: int = Field(
        title="Unrestricted funds",
        description="The portion of funds that are unrestricted",
    )
    employees: int = Field(
        title="Total employees",
        description="The total number of employees",
    )
    employees_permanent: int = Field(
        title="Permanent employees",
        description="The number of permanent employees",
    )
    employees_fixedterm: int = Field(
        title="Fixed-term employees",
        description="The number of fixed-term employees",
    )
    employees_selfemployed: int = Field(
        title="Self-employed employees",
        description="The number of self-employed employees",
    )


class FinancialAccount(BaseModel):
    organisation_name: str = Field(
        title="Organisation name",
        description="The name of the organisation",
    )
    financial_year_end: str = Field(
        title="Financial year end",
        description="The end date of the financial year",
    )
    financial_year_start: str = Field(
        title="Financial year start",
        description="The start date of the financial year",
    )
    currency: str = Field(
        title="Currency",
        description="The ISO code of the currency used in the financial account",
        default="GBP",
    )
    items: FinancialItems = Field(
        title="Financial items",
        description="The financial items reported in the account",
    )
