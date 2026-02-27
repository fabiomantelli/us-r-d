# Funding finder package: Grants.gov client, scoring, and output

from funding.grants_gov_client import (
    build_search_body,
    search_opportunities,
    normalize_opportunity,
    GRANTS_GOV_SEARCH2_URL,
)
from funding.scoring import (
    score_opportunity,
    rank_opportunities,
    score_technical,
    score_ia,
    score_agency,
    score_eligibility,
    score_deadline,
)
from funding.output import (
    print_results,
    export_csv,
    export_markdown,
)

__all__ = [
    "build_search_body",
    "search_opportunities",
    "normalize_opportunity",
    "GRANTS_GOV_SEARCH2_URL",
    "score_opportunity",
    "rank_opportunities",
    "score_technical",
    "score_ia",
    "score_agency",
    "score_eligibility",
    "score_deadline",
    "print_results",
    "export_csv",
    "export_markdown",
]
