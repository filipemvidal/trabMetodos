"""
imprime.py
----------
Gera graficos e tabela-resumo a partir do arquivo CSV do estudo parametrico
do trocador de calor, exibindo watts/metro em funcao do indice_caso e
destacando claramente qual variavel foi alterada e para qual valor.

Uso pela linha de comando:
    python imprime.py
    python imprime.py resultados_parametrico/estudo_parametrico_resultados.csv
    python imprime.py caminho/resultados.csv --saida graficos --mostrar
"""

from __future__ import division, print_function

import argparse
import csv
import math
import os
import sys


COLUNAS_ESPERADAS = (
    "indice_caso",
    "parametro_variado",
    "valor_variado",
    "largura",
    "altura",
    "comprimento",
    "furos_na_linha",
    "furos_na_coluna",
    "total_tubos",
    "diametro_tubo_frio",
    "diametro_tubo_quente",
    "watts/metro",
    "tempo_execucao_s",
)

PARAMETROS_GEOMETRICOS = (
    "largura",
    "altura",
    "comprimento",
    "furos_na_linha",
    "furos_na_coluna",
    "diametro_tubo_frio",
    "diametro_tubo_quente",
)

ROTULOS_PARAMETROS = {
    "base": ("Caso Base (Ref.)", "Base", ""),
    "largura": ("Largura (X)", "L", "m"),
    "altura": ("Altura (Y)", "H", "m"),
    "comprimento": ("Comprimento (Z)", "Z", "m"),
    "furos_na_linha": ("Furos na linha (nx)", "nx", ""),
    "furos_na_coluna": ("Furos na coluna (ny)", "ny", ""),
    "diametro_tubo_frio": ("Diametro tubo frio", "df", "m"),
    "diametro_tubo_quente": ("Diametro tubo quente", "dq", "m"),
    "fatorial": ("Combinacao fatorial", "Fat", ""),
}

CORES_PARAMETROS = {
    "base": "#333333",
    "largura": "#1f77b4",
    "altura": "#ff7f0e",
    "comprimento": "#2ca02c",
    "furos_na_linha": "#d62728",
    "furos_na_coluna": "#9467bd",
    "diametro_tubo_frio": "#17becf",
    "diametro_tubo_quente": "#e377c2",
    "fatorial": "#8c564b",
}

CAMINHO_CSV_PADRAO = os.path.join(
    "resultados_parametrico", "estudo_parametrico_resultados.csv"
)


def _resolver_caminho_csv(caminho_informado):
    if caminho_informado and os.path.isfile(caminho_informado):
        return caminho_informado

    dir_script = os.path.dirname(os.path.abspath(__file__))
    candidatos = [
        CAMINHO_CSV_PADRAO,
        os.path.join("..", "resultados_parametrico", "estudo_parametrico_resultados.csv"),
        "estudo_parametrico_resultados.csv",
        os.path.join("..", "estudo_parametrico_resultados.csv"),
        os.path.join(dir_script, "resultados_parametrico", "estudo_parametrico_resultados.csv"),
        os.path.join(dir_script, "..", "resultados_parametrico", "estudo_parametrico_resultados.csv"),
        os.path.join(dir_script, "estudo_parametrico_resultados.csv"),
    ]
    for candidato in candidatos:
        if os.path.isfile(candidato):
            return candidato
    return caminho_informado or CAMINHO_CSV_PADRAO


def _para_float(valor):
    if valor is None:
        return None
    texto = str(valor).strip()
    if texto == "":
        return None
    try:
        numero = float(texto.replace(",", "."))
    except ValueError:
        return None
    if math.isnan(numero) or math.isinf(numero):
        return None
    return numero


def _para_int(valor):
    numero = _para_float(valor)
    if numero is None:
        return None
    return int(round(numero))


def _formatar_valor_parametro(parametro, valor):
    if parametro == "base" or str(valor).strip().lower() == "base":
        return "Base"
    num = _para_float(valor)
    if num is None:
        return str(valor)
    if parametro in ("furos_na_linha", "furos_na_coluna", "total_tubos"):
        return str(int(round(num)))
    if abs(num - round(num)) < 1e-9:
        return "{:.1f}".format(num)
    return "{:g}".format(round(num, 4))


def _descrever_mudanca(registro, registro_base=None):
    param = str(registro.get("parametro_variado", "")).strip()
    valor = registro.get("valor_variado", "")

    if param == "base":
        return "Caso Base (referencia)", "Base"

    if param == "fatorial" and registro_base is not None:
        mudancas_longas = []
        mudancas_curtas = []
        for nome in PARAMETROS_GEOMETRICOS:
            v_atual = registro.get(nome)
            v_base = registro_base.get(nome)
            if v_atual is None or v_base is None:
                continue
            if abs(float(v_atual) - float(v_base)) > 1e-9:
                nome_legivel, sigla, unidade = ROTULOS_PARAMETROS.get(
                    nome, (nome, nome, "")
                )
                v_fmt = _formatar_valor_parametro(nome, v_atual)
                sufixo = " {}".format(unidade) if unidade else ""
                mudancas_longas.append("{} = {}{}".format(nome_legivel, v_fmt, sufixo))
                mudancas_curtas.append("{}={}".format(sigla, v_fmt))
        if mudancas_longas:
            return ", ".join(mudancas_longas), " | ".join(mudancas_curtas)
        return "Igual ao caso base", "Base"

    nome_legivel, sigla, unidade = ROTULOS_PARAMETROS.get(param, (param, param, ""))
    valor_fmt = _formatar_valor_parametro(param, valor)
    sufixo_unid = " {}".format(unidade) if unidade else ""

    base_info = ""
    if registro_base is not None and param in registro_base:
        v_base = registro_base.get(param)
        if v_base is not None:
            v_base_fmt = _formatar_valor_parametro(param, v_base)
            if v_base_fmt != valor_fmt:
                base_info = " (base: {}{})".format(v_base_fmt, sufixo_unid)

    descricao_completa = "{} -> {}{}{}".format(
        nome_legivel, valor_fmt, sufixo_unid, base_info
    )
    rotulo_curto = "{} = {}{}".format(sigla, valor_fmt, sufixo_unid)
    return descricao_completa, rotulo_curto


def ler_csv_resultados(caminho_csv):
    caminho_resolvido = _resolver_caminho_csv(caminho_csv)
    if not os.path.isfile(caminho_resolvido):
        raise IOError("Arquivo CSV nao encontrado: '{}'".format(caminho_resolvido))

    if sys.version_info[0] >= 3:
        arquivo = open(caminho_resolvido, "r", newline="", encoding="utf-8")
    else:
        arquivo = open(caminho_resolvido, "rb")

    registros = []
    try:
        leitor = csv.DictReader(arquivo)
        colunas_encontradas = leitor.fieldnames or []
        colunas_faltantes = [
            col for col in ("indice_caso", "parametro_variado", "valor_variado", "watts/metro")
            if col not in colunas_encontradas
        ]
        if colunas_faltantes:
            raise ValueError(
                "CSV incompativel. Colunas obrigatorias ausentes: {}".format(
                    ", ".join(colunas_faltantes)
                )
            )

        for linha in leitor:
            reg = {
                "indice_caso": _para_int(linha.get("indice_caso")),
                "parametro_variado": str(linha.get("parametro_variado", "")).strip(),
                "valor_variado": str(linha.get("valor_variado", "")).strip(),
                "largura": _para_float(linha.get("largura")),
                "altura": _para_float(linha.get("altura")),
                "comprimento": _para_float(linha.get("comprimento")),
                "furos_na_linha": _para_int(linha.get("furos_na_linha")),
                "furos_na_coluna": _para_int(linha.get("furos_na_coluna")),
                "total_tubos": _para_int(linha.get("total_tubos")),
                "diametro_tubo_frio": _para_float(linha.get("diametro_tubo_frio")),
                "diametro_tubo_quente": _para_float(linha.get("diametro_tubo_quente")),
                "watts/metro": _para_float(linha.get("watts/metro")),
                "tempo_execucao_s": _para_float(linha.get("tempo_execucao_s")),
            }
            if reg["indice_caso"] is not None:
                registros.append(reg)
    finally:
        arquivo.close()

    registros.sort(key=lambda r: r["indice_caso"])
    return registros


def _identificar_registro_base(registros):
    for reg in registros:
        if reg["parametro_variado"].lower() == "base":
            return reg
    return registros[0] if registros else None


def imprimir_tabela_terminal(registros):
    if not registros:
        print("Nenhum caso encontrado no CSV.")
        return

    reg_base = _identificar_registro_base(registros)
    wm_base = reg_base.get("watts/metro") if reg_base else None

    print("\n" + "=" * 102)
    print("RESULTADOS DO ESTUDO PARAMETRICO (WATTS/METRO POR INDICE DO CASO)")
    print("=" * 102)
    print(
        "{:<6} {:<44} {:>14} {:>12} {:>12}".format(
            "Caso", "Variavel alterada e valor", "Watts/metro", "Var vs Base", "Tempo (s)"
        )
    )
    print("-" * 102)

    validos = []
    for reg in registros:
        desc_completa, _ = _descrever_mudanca(reg, reg_base)
        wm = reg.get("watts/metro")
        tempo = reg.get("tempo_execucao_s")

        if wm is not None:
            validos.append(reg)
            wm_str = "{:.2f} W/m".format(wm)
            if wm_base is not None and abs(wm_base) > 1e-12:
                delta_pct = 100.0 * (wm - wm_base) / abs(wm_base)
                var_str = "{:+.2f}%".format(delta_pct)
            else:
                var_str = "-"
        else:
            wm_str = "INVAL/ERRO"
            var_str = "-"

        tempo_str = "{:.2f}".format(tempo) if tempo is not None else "-"
        print(
            "{:<6} {:<44} {:>14} {:>12} {:>12}".format(
                reg["indice_caso"], desc_completa[:44], wm_str, var_str, tempo_str
            )
        )

    print("-" * 102)
    if validos:
        melhor = max(validos, key=lambda r: r["watts/metro"])
        pior = min(validos, key=lambda r: r["watts/metro"])
        desc_melhor, _ = _descrever_mudanca(melhor, reg_base)
        desc_pior, _ = _descrever_mudanca(pior, reg_base)
        print(
            "Melhor caso: Caso {} ({}) -> {:.2f} W/m".format(
                melhor["indice_caso"], desc_melhor, melhor["watts/metro"]
            )
        )
        print(
            "Menor valor: Caso {} ({}) -> {:.2f} W/m".format(
                pior["indice_caso"], desc_pior, pior["watts/metro"]
            )
        )
    print("=" * 102)


def _agrupar_faixas_consecutivas(registros):
    faixas = []
    for pos, reg in enumerate(registros):
        param = reg["parametro_variado"]
        if not faixas or faixas[-1]["parametro"] != param:
            faixas.append({"parametro": param, "inicio": pos, "fim": pos})
        else:
            faixas[-1]["fim"] = pos
    return faixas


def gerar_graficos_de_csv(caminho_csv, diretorio_saida=None, mostrar=False):
    import matplotlib

    if not mostrar:
        try:
            matplotlib.use("Agg")
        except Exception:
            pass
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    caminho_resolvido = _resolver_caminho_csv(caminho_csv)
    registros = ler_csv_resultados(caminho_resolvido)
    if not registros:
        raise ValueError("O arquivo CSV '{}' nao contem casos validos.".format(caminho_resolvido))

    if diretorio_saida is None:
        diretorio_saida = os.path.dirname(os.path.abspath(caminho_resolvido)) or "."
    if not os.path.isdir(diretorio_saida):
        os.makedirs(diretorio_saida)

    imprimir_tabela_terminal(registros)

    reg_base = _identificar_registro_base(registros)
    wm_base = reg_base.get("watts/metro") if reg_base else None
    validos = [r for r in registros if r.get("watts/metro") is not None]
    if not validos:
        raise ValueError("Nenhum caso possui valor numerico valido em 'watts/metro'.")

    arquivos_gerados = []

    n_casos = len(registros)
    largura_fig = max(12.5, min(24.0, 0.78 * n_casos + 3.0))
    fig, ax = plt.subplots(figsize=(largura_fig, 6.8))

    indices = [r["indice_caso"] for r in registros]
    cores = [
        CORES_PARAMETROS.get(r["parametro_variado"], "#7f7f7f") for r in registros
    ]

    faixas = _agrupar_faixas_consecutivas(registros)
    for idx_faixa, faixa in enumerate(faixas):
        x_ini = registros[faixa["inicio"]]["indice_caso"] - 0.5
        x_fim = registros[faixa["fim"]]["indice_caso"] + 0.5
        if idx_faixa % 2 == 1:
            ax.axvspan(x_ini, x_fim, color="#f2f4f7", alpha=0.85, zorder=0)
        if idx_faixa > 0:
            ax.axvline(x_ini, color="#cfd6de", linestyle=":", linewidth=1.0, zorder=1)

    xs_validos = [r["indice_caso"] for r in validos]
    ys_validos = [r["watts/metro"] for r in validos]
    ax.plot(
        xs_validos,
        ys_validos,
        color="#9aa5b1",
        linewidth=1.4,
        linestyle="-",
        alpha=0.75,
        zorder=2,
    )

    y_min_val = min(ys_validos)
    y_max_val = max(ys_validos)
    margem_y = max((y_max_val - y_min_val) * 0.24, abs(y_max_val) * 0.12, 1.0)
    y_base_barra = max(0.0, y_min_val - margem_y * 0.45)

    for reg, cor in zip(registros, cores):
        x = reg["indice_caso"]
        y = reg["watts/metro"]
        if y is None:
            ax.scatter(
                [x],
                [y_base_barra],
                marker="x",
                color="#b00020",
                s=70,
                linewidths=2.0,
                zorder=4,
            )
            ax.annotate(
                "Invalido",
                xy=(x, y_base_barra),
                xytext=(0, 8),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
                color="#b00020",
                rotation=90,
            )
            continue

        ax.bar(
            x,
            y - y_base_barra,
            bottom=y_base_barra,
            width=0.56,
            color=cor,
            alpha=0.28,
            edgecolor=cor,
            linewidth=1.1,
            zorder=2,
        )
        ax.scatter(
            [x],
            [y],
            color=cor,
            edgecolors="#ffffff",
            linewidths=1.0,
            s=70,
            zorder=4,
        )

    if wm_base is not None:
        ax.axhline(
            wm_base,
            color="#333333",
            linestyle="--",
            linewidth=1.3,
            alpha=0.85,
            zorder=3,
            label="Referencia Caso Base ({:.1f} W/m)".format(wm_base),
        )

    melhor = max(validos, key=lambda r: r["watts/metro"])
    ax.scatter(
        [melhor["indice_caso"]],
        [melhor["watts/metro"]],
        marker="*",
        color="#f5b700",
        edgecolors="#222222",
        linewidths=1.0,
        s=240,
        zorder=6,
    )

    for reg in validos:
        x = reg["indice_caso"]
        y = reg["watts/metro"]
        eh_melhor = x == melhor["indice_caso"]
        if wm_base is not None and abs(wm_base) > 1e-12 and reg["parametro_variado"] != "base":
            delta_pct = 100.0 * (y - wm_base) / abs(wm_base)
            texto_ponto = "{:.1f}\n({:+.1f}%)".format(y, delta_pct)
        else:
            texto_ponto = "{:.1f}".format(y)

        ax.annotate(
            texto_ponto,
            xy=(x, y),
            xytext=(0, 10 if eh_melhor else 7),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.0 if not eh_melhor else 8.8,
            fontweight="bold" if eh_melhor else "normal",
            color="#111111",
            bbox=(
                dict(boxstyle="round,pad=0.22", facecolor="#fff4cc", edgecolor="#c99700", alpha=0.95)
                if eh_melhor
                else None
            ),
            zorder=7,
        )

    y_topo = y_max_val + margem_y * 1.15
    y_texto_faixa = y_max_val + margem_y * 0.90
    ax.set_ylim(y_base_barra, y_topo)
    ax.set_xlim(min(indices) - 0.7, max(indices) + 0.7)

    for faixa in faixas:
        x_meio = 0.5 * (
            registros[faixa["inicio"]]["indice_caso"]
            + registros[faixa["fim"]]["indice_caso"]
        )
        nome_legivel, sigla, _ = ROTULOS_PARAMETROS.get(
            faixa["parametro"], (faixa["parametro"], faixa["parametro"], "")
        )
        rotulo_faixa = (
            sigla if (faixa["fim"] - faixa["inicio"] == 0 and len(nome_legivel) > 12) else nome_legivel
        )
        cor_faixa = CORES_PARAMETROS.get(faixa["parametro"], "#444444")
        ax.text(
            x_meio,
            y_texto_faixa,
            rotulo_faixa,
            ha="center",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color=cor_faixa,
            bbox=dict(
                boxstyle="round,pad=0.22",
                facecolor="#ffffff",
                edgecolor=cor_faixa,
                alpha=0.9,
                linewidth=0.8,
            ),
            zorder=5,
        )

    rotulos_x = []
    for reg in registros:
        _, rotulo_curto = _descrever_mudanca(reg, reg_base)
        rotulos_x.append("Caso {}\n{}".format(reg["indice_caso"], rotulo_curto))

    ax.set_xticks(indices)
    ax.set_xticklabels(rotulos_x, rotation=38, ha="right", fontsize=8.5)
    ax.set_xlabel(
        "Indice do Caso e Variavel Alterada (Parametro = Novo Valor)",
        fontsize=10.5,
        fontweight="bold",
        labelpad=10,
    )
    ax.set_ylabel("Transferencia de Calor por Metro (W/m)", fontsize=10.5, fontweight="bold")

    desc_melhor, _ = _descrever_mudanca(melhor, reg_base)
    ax.set_title(
        "Desempenho Termico (watts/metro) por Indice do Caso\n"
        "Melhor resultado: Caso {} ({}) = {:.2f} W/m".format(
            melhor["indice_caso"], desc_melhor, melhor["watts/metro"]
        ),
        fontsize=12.0,
        fontweight="bold",
        pad=14,
    )
    ax.grid(True, axis="y", linestyle="--", alpha=0.35, zorder=0)

    params_presentes = []
    for reg in registros:
        p = reg["parametro_variado"]
        if p not in params_presentes:
            params_presentes.append(p)

    handles_legenda = [
        Patch(
            facecolor=CORES_PARAMETROS.get(p, "#7f7f7f"),
            edgecolor=CORES_PARAMETROS.get(p, "#7f7f7f"),
            alpha=0.6,
            label="{} ({})".format(
                ROTULOS_PARAMETROS.get(p, (p, p, ""))[0],
                ROTULOS_PARAMETROS.get(p, (p, p, ""))[1],
            ),
        )
        for p in params_presentes
    ]
    ax.legend(
        handles=handles_legenda,
        title="Variavel Alterada",
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        borderaxespad=0.0,
        fontsize=8.5,
        title_fontsize=9.0,
        frameon=True,
    )

    fig.tight_layout()
    caminho_principal = os.path.join(diretorio_saida, "watts_por_metro_por_caso.png")
    fig.savefig(caminho_principal, dpi=300, bbox_inches="tight")
    arquivos_gerados.append(caminho_principal)
    if not mostrar:
        plt.close(fig)

    params_univariados = [
        p for p in PARAMETROS_GEOMETRICOS
        if any(
            r["parametro_variado"] == p and r["watts/metro"] is not None
            for r in registros
        )
    ]

    if params_univariados:
        n_vars = len(params_univariados)
        n_cols = min(3, n_vars)
        n_linhas = int(math.ceil(n_vars / float(n_cols)))
        fig2, axes = plt.subplots(
            n_linhas, n_cols, figsize=(5.2 * n_cols, 3.8 * n_linhas), squeeze=False
        )
        axes_flat = [ax_item for linha in axes for ax_item in linha]

        for idx_p, param in enumerate(params_univariados):
            ax_p = axes_flat[idx_p]
            pontos = sorted(
                [
                    r
                    for r in registros
                    if r["parametro_variado"] == param and r["watts/metro"] is not None
                ],
                key=lambda r: float(r[param]),
            )
            xs = [r[param] for r in pontos]
            ys = [r["watts/metro"] for r in pontos]
            casos_ids = [r["indice_caso"] for r in pontos]
            cor = CORES_PARAMETROS.get(param, "#1f77b4")
            nome_legivel, _, unidade = ROTULOS_PARAMETROS.get(param, (param, param, ""))

            ax_p.plot(xs, ys, marker="o", color=cor, linewidth=2.0, markersize=7)
            if wm_base is not None:
                ax_p.axhline(wm_base, color="#555555", linestyle="--", linewidth=1.0, alpha=0.7)

            for x_pt, y_pt, cid in zip(xs, ys, casos_ids):
                ax_p.annotate(
                    "C{}: {:.1f}".format(cid, y_pt),
                    xy=(x_pt, y_pt),
                    xytext=(0, 7),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8.0,
                )

            xlabel = "{} ({})".format(nome_legivel, unidade) if unidade else nome_legivel
            ax_p.set_xlabel(xlabel, fontsize=9.5, fontweight="bold")
            ax_p.set_ylabel("watts/metro (W/m)", fontsize=9.0)
            ax_p.set_title(nome_legivel, fontsize=10.5, fontweight="bold", color=cor)
            ax_p.grid(True, linestyle="--", alpha=0.35)
            y_span = max(max(ys) - min(ys), abs(max(ys)) * 0.08, 1.0)
            ax_p.set_ylim(min(ys) - y_span * 0.25, max(ys) + y_span * 0.35)

        for idx_extra in range(n_vars, len(axes_flat)):
            axes_flat[idx_extra].axis("off")

        fig2.suptitle(
            "Sensibilidade de watts/metro por Variavel Geometrica (com indice do caso)",
            fontsize=13.0,
            fontweight="bold",
        )
        fig2.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
        caminho_painel = os.path.join(diretorio_saida, "watts_por_metro_por_variavel.png")
        fig2.savefig(caminho_painel, dpi=300, bbox_inches="tight")
        arquivos_gerados.append(caminho_painel)
        if not mostrar:
            plt.close(fig2)

    if mostrar:
        plt.show()

    print("\nGraficos gerados com sucesso:")
    for arq in arquivos_gerados:
        print("  - {}".format(os.path.abspath(arq)))

    return arquivos_gerados


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Plota watts/metro em funcao do indice_caso a partir do CSV "
            "do estudo parametrico, destacando qual variavel mudou e para quanto."
        )
    )
    parser.add_argument(
        "caminho_csv",
        nargs="?",
        default=None,
        help="Caminho do CSV gerado pelo estudo parametrico.",
    )
    parser.add_argument(
        "-s",
        "--saida",
        default=None,
        help="Diretorio onde os graficos PNG serao salvos (padrao: mesma pasta do CSV).",
    )
    parser.add_argument(
        "--mostrar",
        action="store_true",
        help="Exibe os graficos em janela interativa alem de salvar os arquivos PNG.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    gerar_graficos_de_csv(
        caminho_csv=args.caminho_csv,
        diretorio_saida=args.saida,
        mostrar=args.mostrar,
    )


if __name__ == "__main__":
    main()