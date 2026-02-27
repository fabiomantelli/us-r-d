from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml
import requests

from funding.grants_gov_client import search_opportunities
from funding.output import export_csv, export_markdown, print_results
from funding.scoring import rank_opportunities


def load_profile(path: Path) -> dict[str, Any]:
    """
    Load profile from a YAML file.

    Returns:
        The profile as a dict.

    Raises:
        FileNotFoundError: If the file does not exist.
        yaml.YAMLError: If the YAML is invalid.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Perfil não encontrado: {path}")
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if data is None:
        return {}
    return dict(data)


def build_search_params(profile: dict[str, Any]) -> dict[str, Any]:
    """
    Build search_opportunities() keyword arguments from the profile.

    Uses: palavras_chave (tecnicas, ia_ml), preferencias_agencias.filtro,
    parametros_busca.status_oportunidade, parametros_busca.max_resultados_api.
    """
    palavras = profile.get("palavras_chave") or {}
    tecnicas = palavras.get("tecnicas") or []
    ia_ml = palavras.get("ia_ml") or []
    keyword_parts = [str(k).strip() for k in tecnicas + ia_ml if k]
    keyword = " ".join(keyword_parts)

    agencias = profile.get("preferencias_agencias") or {}
    filtro = agencias.get("filtro") or []
    agencies_str = "|".join(str(a).strip() for a in filtro if a)

    params_busca = profile.get("parametros_busca") or {}
    status_list = params_busca.get("status_oportunidade") or ["forecasted", "posted"]
    opp_statuses = "|".join(str(s).strip() for s in status_list if s)
    max_results = params_busca.get("max_resultados_api", 200)

    return {
        "keyword": keyword,
        "agencies": agencies_str or None,
        "opp_statuses": opp_statuses or "forecasted|posted",
        "max_results": max(1, int(max_results)) if max_results is not None else 200,
        "filter_expired": True,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="funding_finder",
        description=(
            "Buscar e ranquear editais de P&D em sistemas elétricos/IA "
            "usando fontes públicas (ex.: Grants.gov)."
        ),
    )

    parser.add_argument(
        "--profile",
        type=Path,
        default=Path("config/profile.yaml"),
        help="Caminho para o arquivo de perfil YAML (padrão: config/profile.yaml).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="Número máximo de editais a exibir (padrão: 20).",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Se informado, exporta os resultados para o caminho CSV especificado.",
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        default=None,
        help="Se informado, exporta os resultados para um arquivo Markdown.",
    )

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        profile = load_profile(args.profile)
    except FileNotFoundError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    except yaml.YAMLError as e:
        print(f"Erro ao ler perfil YAML: {e}", file=sys.stderr)
        return 1

    search_params = build_search_params(profile)

    try:
        opportunities = search_opportunities(**search_params)
    except requests.RequestException as e:
        print(f"Erro de rede ao consultar Grants.gov: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Erro da API Grants.gov: {e}", file=sys.stderr)
        return 1

    ranked = rank_opportunities(opportunities, profile)

    print_results(ranked, top_n=args.top)

    if args.csv:
        export_csv(ranked, args.csv)
        print(f"CSV exportado: {args.csv}")

    if args.markdown:
        export_markdown(ranked, args.markdown)
        print(f"Markdown exportado: {args.markdown}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
