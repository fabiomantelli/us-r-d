"""
Output formatting and export for ranked funding opportunities.

Prints results to the terminal and supports export to CSV and Markdown.
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import Any


def _format_deadline(opportunity: dict[str, Any]) -> str:
    """Format close date for display; prefer raw string, fallback to parsed."""
    close_raw = opportunity.get("close_date") or ""
    if close_raw:
        return str(close_raw)
    close_parsed = opportunity.get("close_date_parsed")
    if close_parsed is not None and hasattr(close_parsed, "strftime"):
        try:
            return close_parsed.strftime("%Y-%m-%d")
        except Exception:
            pass
    return "—"


def _format_agency(opportunity: dict[str, Any]) -> str:
    """Prefer agency name, fallback to agency code."""
    name = (opportunity.get("agency_name") or "").strip()
    code = (opportunity.get("agency_code") or "").strip()
    return name or code or "—"


def _score_breakdown(opportunity: dict[str, Any]) -> str:
    """Build short score breakdown string: tecnico=N, ia=N, agencia=N, eleg=N, prazo=N."""
    labels = {
        "score_tecnico": "tecnico",
        "score_ia": "ia",
        "score_agencia": "agencia",
        "score_elegibilidade": "eleg",
        "score_prazo": "prazo",
    }
    parts = []
    for key, short in labels.items():
        val = opportunity.get(key)
        if val is None:
            continue
        try:
            num = float(val)
            parts.append(f"{short}={num:.1f}")
        except (TypeError, ValueError):
            continue
    return ", ".join(parts) if parts else "—"


def print_results(
    opportunities: list[dict[str, Any]],
    top_n: int = 20,
) -> None:
    """
    Print the top N ranked opportunities to the terminal.

    For each opportunity shows: title, agency, deadline, link, total score,
    and a short score breakdown (tecnico, ia, agencia, elegibilidade, prazo).
    """
    to_show = opportunities[:top_n]
    if not to_show:
        print("Nenhum edital encontrado.")
        return

    ref_date = datetime.now().strftime("%m/%d/%Y")
    print(f"Data de referência (hoje): {ref_date}\n")
    print(f"\n--- Top {len(to_show)} editais (ranqueados) ---\n")
    for i, opp in enumerate(to_show, start=1):
        title = (opp.get("title") or "").strip() or "—"
        agency = _format_agency(opp)
        deadline = _format_deadline(opp)
        url = (opp.get("url") or "").strip() or "—"
        score_total = opp.get("score_total")
        score_str = f"{score_total:.1f}" if score_total is not None else "—"
        breakdown = _score_breakdown(opp)

        print(f"{i}. {title}")
        print(f"   Agência: {agency}")
        print(f"   Data limite: {deadline}")
        print(f"   Link: {url}")
        print(f"   Score: {score_str}  ({breakdown})")
        print()
    print("--- fim da lista ---")


def export_csv(opportunities: list[dict[str, Any]], path: Path) -> None:
    """
    Export the full list of opportunities to a CSV file.

    Columns: id, title, agency_name, agency_code, deadline, url,
    score_total, score_tecnico, score_ia, score_agencia, score_elegibilidade, score_prazo.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "id",
        "title",
        "agency_name",
        "agency_code",
        "close_date",
        "url",
        "score_total",
        "score_tecnico",
        "score_ia",
        "score_agencia",
        "score_elegibilidade",
        "score_prazo",
    ]

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for opp in opportunities:
            row = {
                "id": opp.get("id") or "",
                "title": opp.get("title") or "",
                "agency_name": opp.get("agency_name") or "",
                "agency_code": opp.get("agency_code") or "",
                "close_date": opp.get("close_date") or _format_deadline(opp),
                "url": opp.get("url") or "",
                "score_total": opp.get("score_total"),
                "score_tecnico": opp.get("score_tecnico"),
                "score_ia": opp.get("score_ia"),
                "score_agencia": opp.get("score_agencia"),
                "score_elegibilidade": opp.get("score_elegibilidade"),
                "score_prazo": opp.get("score_prazo"),
            }
            writer.writerow(row)


def export_markdown(opportunities: list[dict[str, Any]], path: Path) -> None:
    """
    Export the list of opportunities to a Markdown file with a table.

    Table columns: #, Title, Agency, Deadline, Score, Link.
    Suitable for manual review.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Editais ranqueados",
        "",
        "| # | Title | Agency | Deadline | Score | Link |",
        "|---|-------|--------|----------|-------|------|",
    ]

    for i, opp in enumerate(opportunities, start=1):
        title = (opp.get("title") or "").strip() or "—"
        # Escape pipe and newlines for Markdown table
        title_esc = title.replace("|", "\\|").replace("\n", " ")
        agency = _format_agency(opp).replace("|", "\\|").replace("\n", " ")
        deadline = _format_deadline(opp)
        score_total = opp.get("score_total")
        score_str = f"{score_total:.1f}" if score_total is not None else "—"
        url = (opp.get("url") or "").strip() or ""
        link_cell = f"[Abrir]({url})" if url else "—"
        lines.append(f"| {i} | {title_esc} | {agency} | {deadline} | {score_str} | {link_cell} |")

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
