# -*- coding: utf-8 -*-
from __future__ import print_function

import os
import sys

try:
    import pandas as pd
except ImportError:
    raise SystemExit(
        'Para gerar arquivos .xlsx, instale pandas e openpyxl.\n'
        'Comando sugerido:\n\n'
        '    python -m pip install pandas openpyxl\n'
    )


def converter_csv_para_xlsx(pasta_saida, nome_xlsx='resultados.xlsx'):
    arquivos_csv = []

    for raiz, _, arquivos in os.walk(pasta_saida):
        for arquivo in arquivos:
            if arquivo.lower().endswith('.csv'):
                arquivos_csv.append(os.path.join(raiz, arquivo))

    if not arquivos_csv:
        print(f'Nenhum arquivo CSV encontrado em: {pasta_saida}')
        return None

    caminho_xlsx = os.path.join(pasta_saida, nome_xlsx)

    nomes_planilhas_usados = []

    with pd.ExcelWriter(caminho_xlsx, engine='openpyxl') as escritor:
        for caminho_csv in sorted(arquivos_csv):
            nome_base = os.path.splitext(os.path.basename(caminho_csv))[0]

            nome_planilha = nome_base.replace('-', '_').replace('.', '_')
            nome_planilha = nome_planilha[:31]

            nome_original = nome_planilha
            contador = 1

            while nome_planilha in nomes_planilhas_usados:
                sufixo = f'_{contador}'
                nome_planilha = nome_original[:31 - len(sufixo)] + sufixo
                contador += 1

            nomes_planilhas_usados.append(nome_planilha)

            try:
                dataframe = pd.read_csv(caminho_csv)
            except pd.errors.EmptyDataError:
                dataframe = pd.DataFrame()

            dataframe.to_excel(
                escritor,
                sheet_name=nome_planilha,
                index=False
            )

    print(f'Arquivo XLSX gerado: {os.path.abspath(caminho_xlsx)}')
    return caminho_xlsx


if __name__ == '__main__':
    pasta = sys.argv[1] if len(sys.argv) > 1 else 'resultados'
    nome_arquivo_xlsx = sys.argv[2] if len(sys.argv) > 2 else 'resultados.xlsx'

    converter_csv_para_xlsx(
        pasta_saida=pasta,
        nome_xlsx=nome_arquivo_xlsx
    )