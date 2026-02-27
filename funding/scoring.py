"""
Rule-based scoring for funding opportunities.

Computes technical, IA/ML, agency, eligibility, and deadline scores
from profile keywords and weights, then combines them into a total score
for ranking.
"""

from datetime import datetime
from typing import Any


def _get_text(opportunity: dict[str, Any]) -> str:
    """Build a single searchable text from title and description."""
    parts = [
        opportunity.get("title") or "",
        opportunity.get("description") or "",
    ]
    return " ".join(str(p) for p in parts if p).lower()


def _count_weighted_matches(text: str, word_weights: dict[str, float]) -> float:
    """
    Count case-insensitive occurrences of each phrase in text, weighted.
    Longer phrases are checked first so that e.g. "phasor measurement unit"
    is counted once with its weight, not also as "phasor" again (no double-count).
    """
    if not text or not word_weights:
        return 0.0
    # Sort by phrase length descending: match longest first
    sorted_phrases = sorted(word_weights.keys(), key=len, reverse=True)
    score = 0.0
    i = 0
    while i < len(text):
        matched = False
        for phrase in sorted_phrases:
            weight = word_weights.get(phrase, 0.0)
            if weight == 0:
                continue
            end = i + len(phrase)
            if end <= len(text) and text[i:end] == phrase.lower():
                score += weight
                i = end
                matched = True
                break
        if not matched:
            i += 1
    return score


def score_technical(text: str, profile: dict[str, Any]) -> float:
    """
    Technical score: weighted count of technical keywords (synchrophasor, PMU,
    grid, distribution, resilience, etc.) in the opportunity text.
    """
    bonus = (profile.get("bonus_score") or {}).get("palavras_tecnicas") or {}
    if not bonus:
        return 0.0
    return _count_weighted_matches(text, bonus)


def score_ia(text: str, profile: dict[str, Any]) -> float:
    """
    IA/Big Data score: weighted count of AI/ML-related terms (machine learning,
    AI, data analytics, big data, time series, predictive, etc.).
    """
    bonus = (profile.get("bonus_score") or {}).get("palavras_ia") or {}
    if not bonus:
        return 0.0
    return _count_weighted_matches(text, bonus)


def score_agency(opportunity: dict[str, Any], profile: dict[str, Any]) -> float:
    """
    Agency score: fixed bonus when the opportunity's agency is one of the
    preferred agencies (DOE, ARPA-E, NSF, etc.) from profile bonus_agencias.
    """
    bonus_agencies = (
        (profile.get("preferencias_agencias") or {}).get("bonus_agencias") or {}
    )
    if not bonus_agencies:
        return 0.0

    agency_code = (opportunity.get("agency_code") or "").strip().upper()
    agency_name = (opportunity.get("agency_name") or "").strip()

    for key, value in bonus_agencies.items():
        key_str = str(key).strip().upper()
        if agency_code == key_str:
            return float(value)
        if key_str in agency_code:
            return float(value)
        if key_str.replace("-", " ") in agency_name.upper():
            return float(value)
        if key in agency_name:
            return float(value)

    return 0.0


def score_eligibility(opportunity: dict[str, Any], profile: dict[str, Any]) -> float:
    """
    Eligibility score: positive for preferred eligibility types (e.g. higher
    education, nonprofits, unrestricted), negative if text contains phrases
    to penalize (e.g. foreign governments only).
    """
    elig_config = profile.get("elegibilidade") or {}
    preferida = elig_config.get("preferida") or []
    penalizar = elig_config.get("penalizar_se_contem") or []

    # Support multiple possible keys from API or future detail fetch
    elig_text = (
        opportunity.get("eligibility")
        or opportunity.get("eligibility_text")
        or opportunity.get("eligibilities")
        or ""
    )
    if isinstance(elig_text, list):
        elig_text = " ".join(str(x) for x in elig_text)
    elig_text = (elig_text or "").strip().lower()
    if not elig_text:
        return 0.0

    score = 0.0
    for phrase in preferida:
        if phrase.lower() in elig_text:
            score += 1.0
    for phrase in penalizar:
        if phrase.lower() in elig_text:
            score -= 2.0
    return score


def score_deadline(opportunity: dict[str, Any], profile: dict[str, Any]) -> float:
    """
    Deadline score: penalize opportunities with very short time to close
    (e.g. less than min_dias_restantes days).
    """
    regras = profile.get("regras_prazo") or {}
    min_dias = regras.get("min_dias_restantes", 30)
    penalidade = regras.get("penalidade_menos_30_dias", -2.0)

    close_dt = opportunity.get("close_date_parsed")
    if close_dt is None:
        return 0.0

    today = datetime.now().date()
    try:
        close_date = close_dt.date() if hasattr(close_dt, "date") else close_dt
    except Exception:
        return 0.0

    days_left = (close_date - today).days
    if days_left < min_dias:
        return float(penalidade)
    return 0.0


def score_opportunity(
    opportunity: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    """
    Compute all score components and total for a single opportunity.

    Uses weights from profile.pesos_score to combine:
      score_total = w_tecnico * score_tecnico + w_ia * score_ia + w_agencia * score_agencia
                   + w_elegibilidade * score_elegibilidade + w_prazo * score_prazo

    Returns the same opportunity dict with added keys:
      score_tecnico, score_ia, score_agencia, score_elegibilidade, score_prazo,
      score_total
    """
    text = _get_text(opportunity)

    s_tecnico = score_technical(text, profile)
    s_ia = score_ia(text, profile)
    s_agencia = score_agency(opportunity, profile)
    s_elegibilidade = score_eligibility(opportunity, profile)
    s_prazo = score_deadline(opportunity, profile)

    pesos = profile.get("pesos_score") or {}
    w_tecnico = float(pesos.get("tecnico", 1.0))
    w_ia = float(pesos.get("ia", 1.0))
    w_agencia = float(pesos.get("agencia", 1.0))
    w_elegibilidade = float(pesos.get("elegibilidade", 1.0))
    w_prazo = float(pesos.get("prazo", 1.0))

    score_total = (
        w_tecnico * s_tecnico
        + w_ia * s_ia
        + w_agencia * s_agencia
        + w_elegibilidade * s_elegibilidade
        + w_prazo * s_prazo
    )

    result = dict(opportunity)
    result["score_tecnico"] = s_tecnico
    result["score_ia"] = s_ia
    result["score_agencia"] = s_agencia
    result["score_elegibilidade"] = s_elegibilidade
    result["score_prazo"] = s_prazo
    result["score_total"] = score_total
    return result


def rank_opportunities(
    opportunities: list[dict[str, Any]], profile: dict[str, Any]
) -> list[dict[str, Any]]:
    """
    Score each opportunity and return the list sorted by score_total descending.
    """
    scored = [score_opportunity(opp, profile) for opp in opportunities]
    return sorted(scored, key=lambda o: o.get("score_total", 0.0), reverse=True)
