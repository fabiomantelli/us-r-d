# Funding Finder CLI

Script em Python para buscar e ranquear editais de P&D em sistemas elétricos/IA (principalmente nos EUA) usando a API pública do Grants.gov.

## Requisitos

- Python 3.10 ou superior
- `pip` configurado no sistema

## Instalação

Crie (opcional) e ative um ambiente virtual e instale as dependências:

```bash
python -m venv .venv
source .venv/bin/activate  # macOS / Linux

pip install -r requirements.txt
```

## Uso básico

Após instalar as dependências, execute:

```bash
python funding_finder.py --help
```

Exemplo de chamada (a funcionalidade de busca/ranqueamento será implementada em etapas futuras):

```bash
python funding_finder.py --top 20
```

