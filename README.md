# Controle de Visitantes

Aplicação desktop construída em Python para registrar, monitorar e analisar o fluxo de visitantes por cidade, estado e tipo de veículo. Os dados são armazenados em SQLite e podem ser exportados para planilhas do Excel com gráficos de pizza e comparações temporais.

## Recursos principais

- Cadastro de visitas com data, quantidade, cidade, estado e veículo.
- Listagem com filtros por período.
- Exportação de relatórios diário, mensal e anual em planilhas Excel com gráficos automáticos (bibliotecas `pandas` e `xlsxwriter`).
- Comparação entre anos (dados agregados mês a mês) e entre meses (dados semanais) com gráficos integrados.

## Requisitos

- Python 3.10+
- Dependências listadas em `requirements.txt`:
  - `pandas`
  - `matplotlib`
  - `xlsxwriter`

Instale-as com:

```bash
pip install -r requirements.txt
```

## Como executar

1. Garanta que o virtualenv ou ambiente de Python esteja configurado.
2. Instale as dependências.
3. Execute o aplicativo:

```bash
python -m app.main
```

Ao iniciar, o banco de dados será criado automaticamente na pasta `data/visits.db`. Os relatórios exportados são gravados na pasta `exports/`.

## Organização do código

- `app/database.py`: inicialização e conexão com o banco SQLite.
- `app/repository.py`: operações de leitura e escrita dos dados.
- `app/reporting.py`: geração de planilhas Excel com gráficos.
- `app/analytics.py`: agregações para os gráficos de comparação.
- `app/main.py`: interface Tkinter com abas de cadastro, listagem, relatórios e comparações.

## Dados de exemplo

Para facilitar testes manuais, é possível inserir dados diretamente pela interface ou utilizar o shell Python:

```python
from app.database import initialize_database, seed_sample_data
initialize_database()
seed_sample_data([
    ("2024-01-10", 35, "São Paulo", "SP", "Carro"),
    ("2024-01-12", 12, "Curitiba", "PR", "Ônibus"),
])
```

Isso populará o banco com alguns registros iniciais que podem ser visualizados na aplicação.
