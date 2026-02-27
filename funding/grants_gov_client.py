"""
Grants.gov API client for the search2 endpoint.

Builds POST requests, calls the public search2 API, and normalizes results
into a consistent structure for the rule-based scorer.
"""

import logging
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urljoin

import requests

logger = logging.getLogger(__name__)

# Production search2 endpoint (no authentication required)
GRANTS_GOV_BASE_URL = "https://api.grants.gov"
GRANTS_GOV_SEARCH2_PATH = "/v1/api/search2"
GRANTS_GOV_SEARCH2_URL = urljoin(GRANTS_GOV_BASE_URL, GRANTS_GOV_SEARCH2_PATH)

# Public URL for a single opportunity (id from API response)
GRANTS_GOV_OPP_DETAIL_URL_TEMPLATE = "https://www.grants.gov/search-results-detail/{}"


def build_search_body(
    keyword: str = "",
    *,
    agencies: Optional[str] = None,
    opp_statuses: Optional[str] = None,
    funding_categories: Optional[str] = None,
    eligibilities: Optional[str] = None,
    aln: Optional[str] = None,
    opp_num: Optional[str] = None,
    rows: int = 25,
    start_record_num: int = 0,
) -> dict[str, Any]:
    """
    Build the JSON body for a POST request to the Grants.gov search2 API.

    Args:
        keyword: Search term(s). Can be space-separated for multiple words.
        agencies: Pipe-separated agency codes (e.g. "DOE|NSF|HHS").
        opp_statuses: Pipe-separated statuses, e.g. "forecasted|posted".
        funding_categories: Pipe-separated category codes.
        eligibilities: Pipe-separated eligibility codes.
        aln: Assistance Listing Number filter.
        opp_num: Specific opportunity number.
        rows: Number of results per page (API limit may apply).
        start_record_num: Pagination offset (0-based).

    Returns:
        Dict suitable for JSON body of POST to search2.
    """
    body: dict[str, Any] = {
        "rows": max(1, min(rows, 500)),
        "keyword": keyword.strip() if keyword else "",
        "oppNum": opp_num or "",
        "eligibilities": eligibilities or "",
        "agencies": agencies or "",
        "oppStatuses": opp_statuses or "forecasted|posted",
        "aln": aln or "",
        "fundingCategories": funding_categories or "",
        "startRecordNum": start_record_num,
    }
    return body


def _parse_date(s: Optional[str]) -> Optional[datetime]:
    """Parse closeDate/openDate from API (e.g. '10/11/2023' or '') into datetime."""
    if not s or not str(s).strip():
        return None
    try:
        return datetime.strptime(str(s).strip(), "%m/%d/%Y")
    except ValueError:
        try:
            return datetime.strptime(str(s).strip(), "%Y-%m-%d")
        except ValueError:
            logger.debug("Could not parse date: %r", s)
            return None


def normalize_opportunity(hit: dict[str, Any]) -> dict[str, Any]:
    """
    Normalize a single opportunity from the search2 oppHits array.

    Produces a flat dict with consistent keys for the scorer and output modules.
    The search2 API does not return description/synopsis text; only fetchOpportunity
    would provide it. We expose a 'description' field (empty string) for future use.
    """
    opp_id = hit.get("id") or ""
    if isinstance(opp_id, (int, float)):
        opp_id = str(int(opp_id))

    open_date_raw = hit.get("openDate")
    close_date_raw = hit.get("closeDate")
    open_dt = _parse_date(open_date_raw)
    close_dt = _parse_date(close_date_raw)

    return {
        "id": opp_id,
        "number": hit.get("number") or "",
        "title": hit.get("title") or "",
        "agency_code": hit.get("agencyCode") or "",
        "agency_name": hit.get("agencyName") or "",
        "open_date": open_date_raw if open_date_raw else "",
        "close_date": close_date_raw if close_date_raw else "",
        "open_date_parsed": open_dt,
        "close_date_parsed": close_dt,
        "opp_status": hit.get("oppStatus") or "",
        "doc_type": hit.get("docType") or "",
        "aln_list": hit.get("alnist") or [],
        "description": hit.get("description") or hit.get("synopsis") or "",
        "url": GRANTS_GOV_OPP_DETAIL_URL_TEMPLATE.format(opp_id) if opp_id else "",
    }


def _is_expired(normalized: dict[str, Any]) -> bool:
    """True if the opportunity has a close date in the past."""
    close = normalized.get("close_date_parsed")
    if close is None:
        return False  # No close date => not expired
    return close.date() < datetime.now().date()


def search_raw(body: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
    """
    Send a POST request to the search2 API and return the JSON response.

    Raises:
        requests.RequestException: On network or HTTP errors.
        ValueError: If the API returns an error code (errorcode != 0).
    """
    resp = requests.post(
        GRANTS_GOV_SEARCH2_URL,
        json=body,
        headers={"Content-Type": "application/json"},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()

    errorcode = data.get("errorcode", -1)
    if errorcode != 0:
        msg = data.get("msg", "Unknown error")
        raise ValueError(f"Grants.gov API error (code={errorcode}): {msg}")

    return data


def search_opportunities(
    keyword: str = "",
    *,
    agencies: Optional[str] = None,
    opp_statuses: Optional[str] = None,
    funding_categories: Optional[str] = None,
    eligibilities: Optional[str] = None,
    aln: Optional[str] = None,
    opp_num: Optional[str] = None,
    rows: int = 25,
    start_record_num: int = 0,
    max_results: Optional[int] = None,
    filter_expired: bool = True,
    timeout: int = 30,
) -> list[dict[str, Any]]:
    """
    Query the Grants.gov search2 API and return a list of normalized opportunities.

    If max_results is greater than rows, multiple pages are requested until
    max_results is reached or no more results are returned.

    Args:
        keyword: Search keyword(s).
        agencies: Pipe-separated agency codes (e.g. "DOE|NSF").
        opp_statuses: e.g. "forecasted|posted".
        funding_categories: Pipe-separated category codes.
        eligibilities: Pipe-separated eligibility codes.
        aln: Assistance Listing Number.
        opp_num: Specific opportunity number.
        rows: Page size per API call.
        start_record_num: Initial offset (usually 0).
        max_results: Cap total results (None = single page only).
        filter_expired: If True, drop opportunities whose close date is in the past.
        timeout: Request timeout in seconds.

    Returns:
        List of normalized opportunity dicts (title, agency_code, close_date, url, etc.).
    """
    if max_results is not None and max_results <= 0:
        return []

    body = build_search_body(
        keyword=keyword,
        agencies=agencies,
        opp_statuses=opp_statuses,
        funding_categories=funding_categories,
        eligibilities=eligibilities,
        aln=aln,
        opp_num=opp_num,
        rows=rows,
        start_record_num=start_record_num,
    )

    all_normalized: list[dict[str, Any]] = []
    current_start = start_record_num
    page_size = body["rows"]

    while True:
        body["startRecordNum"] = current_start
        body["rows"] = page_size
        if max_results is not None:
            remaining = max_results - len(all_normalized)
            if remaining <= 0:
                break
            body["rows"] = min(page_size, remaining)

        data = search_raw(body, timeout=timeout)
        payload = data.get("data") or {}
        hits = payload.get("oppHits") or []
        hit_count = payload.get("hitCount") or 0

        for hit in hits:
            norm = normalize_opportunity(hit)
            if filter_expired and _is_expired(norm):
                continue
            all_normalized.append(norm)
            if max_results is not None and len(all_normalized) >= max_results:
                break

        if not hits or len(hits) < body["rows"]:
            break
        if max_results is not None and len(all_normalized) >= max_results:
            break
        current_start += len(hits)
        if current_start >= hit_count:
            break

    return all_normalized
