"""
imprime_2.py
------------
Gera graficos e tabela-resumo a partir do arquivo CSV do historico de
otimizacao do trocador de calor, exibindo valor_objetivo em funcao de
avaliacao e destacando a evolucao dos parametros geometricos.

Uso pela linha de comando:
    python imprime_2.py
    python imprime_2.py resultados_otimizacao/otimizacao_historico.csv
    python imprime_2.py caminho/otimizacao_historico.csv --saida graficos --mostrar
"""

from __future__ import division, print_function

import argparse
import csv
import math
import os
import sys


COLUNAS_ESPERADAS = (
    "avaliacao",
    "iteracao",
    "fase",
    "largura",
    "altura",
    "comprimento",
    "furos_na_linha",
    "furos_na_coluna",
    "total_tubos",
    "diametro_tubo_frio",
    "diametro_tubo_quente",
    "viavel",
    "valor_objetivo",
    "melhor_objetivo_ate_agora",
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
    "largura": ("Largura (X)", "L", "m"),
    "altura": ("Altura (Y)", "H", "m"),
    "comprimento": ("Comprimento (Z)", "Z", "m"),
    "furos_na_linha": ("Furos na linha (nx)", "nx", ""),
    "furos_na_coluna": ("Furos na coluna (ny)", "ny", ""),
    "diametro_tubo_frio": ("Diametro tubo frio", "df", "m"),
    "diametro_tubo_quente": ("Diametro tubo quente", "dq", "m"),
}

CORES_PARAMETROS = {
    "largura": "#1f77b4",
    "altura": "#ff7f0e",
    "comprimento": "#2ca02c",
    "furos_na_linha": "#d62728",
    "furos_na_coluna": "#9467bd",
    "diametro_tubo_frio": "#17becf",
    "diametro_tubo_quente": "#e377c2",
}

ROTULOS_FASES = {
    "inicial": ("Inicial (Ref.)", "Ini"),
    "exploracao_lhs": ("Exploracao LHS", "LHS"),
    "busca_exploratoria": ("Busca Exploratoria", "Expl"),
    "passo_padrao": ("Passo Padrao", "Passo"),
    "avaliacao": ("Avaliacao", "Av"),
}

CORES_FASES = {
    "inicial": "#333333",
    "exploracao_lhs": "#1f77b4",
    "busca_exploratoria": "#ff7f0e",
    "passo_padrao": "#2ca02c",
    "avaliacao": "#1f77b4",
}

CAMINHO_CSV_PADRAO = os.path.join(
    "resultados_otimizacao", "otimizacao_historico.csv"
)


def _resolver_caminho_csv(caminho_informado):
    if caminho_informado and os.path.isfile(caminho_informado):
        return caminho_informado

    dir_script = os.path.dirname(os.path.abspath(__file__))
    candidatos = [
        CAMINHO_CSV_PADRAO,
        os.path.join("..", "resultados_otimizacao", "otimizacao_historico.csv"),
        "otimizacao_historico.csv",
        os.path.join("..", "otimizacao_historico.csv"),
        os.path.join(dir_script, "resultados_otimizacao", "otimizacao_historico.csv"),
        os.path.join(dir_script, "..", "resultados_otimizacao", "otimizacao_historico.csv"),
        os.path.join(dir_script, "otimizacao_historico.csv"),
    ]
    for candidato in candidatos:
        if os.path.isfile(candidato):
            return os.path.normpath(candidato)
    return caminho_informado or CAMINHO_CSV_PADRAO


def _para_float(valor):
    if valor is None:
        return None
    texto = str(valor).strip()
    if texto == "" or texto.lower() == "nan":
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


def _para_bool(valor):
    if valor is None:
        return True
    if isinstance(valor, bool):
        return valor
    texto = str(valor).strip().lower()
    if texto == "":
        return True
    if texto in ("true", "1", "sim", "yes", "t"):
        return True
    if texto in ("false", "0", "nao", "no", "f"):
        return False
    return True


def _formatar_valor_parametro(parametro, valor):
    num = _para_float(valor)
    if num is None:
        return str(valor)
    if parametro in ("furos_na_linha", "furos_na_coluna", "total_tubos"):
        return str(int(round(num)))
    if abs(num - round(num)) < 1e-9:
        return "{:.1f}".format(num)
    return "{:g}".format(round(num, 4))


def _descrever_avaliacao(registro, registro_base=None):
    fase = str(registro.get("fase", "")).strip()
    if registro_base is not None and registro.get("avaliacao") == registro_base.get("avaliacao"):
        return "Avaliacao Inicial (referencia)", "Inicial"
    if fase.lower() == "inicial":
        return "Avaliacao Inicial (referencia)", "Inicial"

    l_val = registro.get("largura")
    h_val = registro.get("altura")
    z_val = registro.get("comprimento")
    nx_val = registro.get("furos_na_linha")
    ny_val = registro.get("furos_na_coluna")
    df_val = registro.get("diametro_tubo_frio")
    dq_val = registro.get("diametro_tubo_quente")

    partes_completas = []
    if l_val is not None and h_val is not None and z_val is not None:
        partes_completas.append(
            "L={:.2f}, H={:.2f}, Z={:.2f} m".format(l_val, h_val, z_val)
        )
    if nx_val is not None and ny_val is not None:
        partes_completas.append("{}x{} tubos".format(nx_val, ny_val))
    if df_val is not None and dq_val is not None:
        partes_completas.append("df={:.3f}, dq={:.3f}".format(df_val, dq_val))

    descricao_completa = " | ".join(partes_completas) if partes_completas else (
        "Avaliacao {}".format(registro.get("avaliacao"))
    )

    if l_val is not None and h_val is not None and z_val is not None and nx_val is not None and ny_val is not None:
        rotulo_curto = "{:.2f}x{:.2f}x{:.2f} ({}x{})".format(
            l_val, h_val, z_val, nx_val, ny_val
        )
    elif nx_val is not None and ny_val is not None:
        rotulo_curto = "{}x{} tubos".format(nx_val, ny_val)
    else:
        _, sigla_fase = ROTULOS_FASES.get(fase, (fase, fase or "Av"))
        rotulo_curto = sigla_fase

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
            col for col in ("avaliacao", "valor_objetivo")
            if col not in colunas_encontradas
        ]
        if colunas_faltantes:
            raise ValueError(
                "CSV incompativel. Colunas obrigatorias ausentes: {}".format(
                    ", ".join(colunas_faltantes)
                )
            )

        for linha in leitor:
            fase_raw = str(linha.get("fase", "")).strip()
            viavel = _para_bool(linha.get("viavel", True))
            val_obj = _para_float(linha.get("valor_objetivo"))
            if not viavel:
                val_obj = None

            reg = {
                "avaliacao": _para_int(linha.get("avaliacao")),
                "iteracao": _para_int(linha.get("iteracao")),
                "fase": fase_raw if fase_raw else "avaliacao",
                "largura": _para_float(linha.get("largura")),
                "altura": _para_float(linha.get("altura")),
                "comprimento": _para_float(linha.get("comprimento")),
                "furos_na_linha": _para_int(linha.get("furos_na_linha")),
                "furos_na_coluna": _para_int(linha.get("furos_na_coluna")),
                "total_tubos": _para_int(linha.get("total_tubos")),
                "diametro_tubo_frio": _para_float(linha.get("diametro_tubo_frio")),
                "diametro_tubo_quente": _para_float(linha.get("diametro_tubo_quente")),
                "viavel": viavel,
                "valor_objetivo": val_obj,
                "melhor_objetivo_ate_agora": _para_float(
                    linha.get("melhor_objetivo_ate_agora")
                ),
                "tempo_execucao_s": _para_float(linha.get("tempo_execucao_s")),
            }
            if reg["avaliacao"] is not None:
                registros.append(reg)
    finally:
        arquivo.close()

    registros.sort(key=lambda r: r["avaliacao"])
    return registros


def _identificar_registro_base(registros):
    for reg in registros:
        if reg.get("fase", "").lower() == "inicial":
            return reg
    return registros[0] if registros else None


def imprimir_tabela_terminal(registros):
    if not registros:
        print("Nenhuma avaliacao encontrada no CSV.")
        return

    reg_base = _identificar_registro_base(registros)
    obj_base = reg_base.get("valor_objetivo") if reg_base else None

    print("\n" + "=" * 112)
    print("RESULTADOS DA OTIMIZACAO (VALOR_OBJETIVO POR AVALIACAO)")
    print("=" * 112)
    print(
        "{:<6} {:<19} {:<37} {:>16} {:>12} {:>12}".format(
            "Aval", "Fase", "Geometria", "Valor Objetivo", "Var vs Ini", "Tempo (s)"
        )
    )
    print("-" * 112)

    validos = []
    for reg in registros:
        desc_completa, _ = _descrever_avaliacao(reg, reg_base)
        obj = reg.get("valor_objetivo")
        tempo = reg.get("tempo_execucao_s")
        fase = reg.get("fase", "-")

        if obj is not None:
            validos.append(reg)
            obj_str = "{:.2f}".format(obj)
            if obj_base is not None and abs(obj_base) > 1e-12:
                delta_pct = 100.0 * (obj - obj_base) / abs(obj_base)
                var_str = "{:+.2f}%".format(delta_pct)
            else:
                var_str = "-"
        else:
            obj_str = "INVAL/ERRO"
            var_str = "-"

        tempo_str = "{:.2f}".format(tempo) if tempo is not None else "-"
        print(
            "{:<6} {:<19} {:<37} {:>16} {:>12} {:>12}".format(
                reg["avaliacao"], fase[:19], desc_completa[:37], obj_str, var_str, tempo_str
            )
        )

    print("-" * 112)
    if validos:
        melhor = max(validos, key=lambda r: r["valor_objetivo"])
        pior = min(validos, key=lambda r: r["valor_objetivo"])
        desc_melhor, _ = _descrever_avaliacao(melhor, reg_base)
        desc_pior, _ = _descrever_avaliacao(pior, reg_base)
        print(
            "Melhor avaliacao: Avaliacao {} ({}) -> {:.2f}".format(
                melhor["avaliacao"], desc_melhor, melhor["valor_objetivo"]
            )
        )
        print(
            "Menor valor:      Avaliacao {} ({}) -> {:.2f}".format(
                pior["avaliacao"], desc_pior, pior["valor_objetivo"]
            )
        )
    print("=" * 112)


def _agrupar_faixas_consecutivas(registros):
    faixas = []
    for pos, reg in enumerate(registros):
        fase = reg.get("fase", "avaliacao")
        if not faixas or faixas[-1]["fase"] != fase:
            faixas.append({"fase": fase, "inicio": pos, "fim": pos})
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
        raise ValueError("O arquivo CSV '{}' nao contem avaliacoes validas.".format(caminho_resolvido))

    if diretorio_saida is None:
        diretorio_saida = os.path.dirname(os.path.abspath(caminho_resolvido)) or "."
    if not os.path.isdir(diretorio_saida):
        os.makedirs(diretorio_saida)

    imprimir_tabela_terminal(registros)

    reg_base = _identificar_registro_base(registros)
    obj_base = reg_base.get("valor_objetivo") if reg_base else None
    validos = [r for r in registros if r.get("valor_objetivo") is not None]
    if not validos:
        raise ValueError("Nenhuma avaliacao possui valor numerico valido em 'valor_objetivo'.")

    arquivos_gerados = []

    n_avals = len(registros)
    largura_fig = max(13.5, min(26.0, 0.48 * n_avals + 3.5))
    fig, ax = plt.subplots(figsize=(largura_fig, 7.0))

    avaliacoes = [r["avaliacao"] for r in registros]
    cores = [
        CORES_FASES.get(r["fase"], "#7f7f7f") for r in registros
    ]

    faixas = _agrupar_faixas_consecutivas(registros)
    for idx_faixa, faixa in enumerate(faixas):
        x_ini = registros[faixa["inicio"]]["avaliacao"] - 0.5
        x_fim = registros[faixa["fim"]]["avaliacao"] + 0.5
        if idx_faixa % 2 == 1:
            ax.axvspan(x_ini, x_fim, color="#f2f4f7", alpha=0.85, zorder=0)
        if idx_faixa > 0:
            ax.axvline(x_ini, color="#cfd6de", linestyle=":", linewidth=1.0, zorder=1)

    xs_validos = [r["avaliacao"] for r in validos]
    ys_validos = [r["valor_objetivo"] for r in validos]
    ax.plot(
        xs_validos,
        ys_validos,
        color="#9aa5b1",
        linewidth=1.3,
        linestyle="-",
        alpha=0.75,
        zorder=2,
    )

    xs_acum = []
    ys_acum = []
    melhor_ate_agora = -float("inf")
    for r in registros:
        val_m = r.get("melhor_objetivo_ate_agora")
        if val_m is None and r.get("valor_objetivo") is not None:
            melhor_ate_agora = max(melhor_ate_agora, r["valor_objetivo"])
            val_m = melhor_ate_agora
        elif val_m is not None:
            melhor_ate_agora = max(melhor_ate_agora, val_m)
        if val_m is not None:
            xs_acum.append(r["avaliacao"])
            ys_acum.append(val_m)

    if xs_acum:
        ax.step(
            xs_acum,
            ys_acum,
            where="post",
            color="#d62728",
            linewidth=2.0,
            linestyle="-",
            alpha=0.9,
            zorder=5,
            label="Melhor objetivo acumulado",
        )

    y_min_val = min(ys_validos)
    y_max_val = max(ys_validos)
    margem_y = max((y_max_val - y_min_val) * 0.24, abs(y_max_val) * 0.12, 1.0)
    y_base_barra = max(0.0, y_min_val - margem_y * 0.45)

    for reg, cor in zip(registros, cores):
        x = reg["avaliacao"]
        y = reg["valor_objetivo"]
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
            alpha=0.26,
            edgecolor=cor,
            linewidth=1.0,
            zorder=2,
        )
        ax.scatter(
            [x],
            [y],
            color=cor,
            edgecolors="#ffffff",
            linewidths=0.9,
            s=58,
            zorder=4,
        )

    if obj_base is not None:
        ax.axhline(
            obj_base,
            color="#333333",
            linestyle="--",
            linewidth=1.3,
            alpha=0.85,
            zorder=3,
            label="Referencia Inicial ({:.2e})".format(obj_base),
        )

    melhor = max(validos, key=lambda r: r["valor_objetivo"])
    ax.scatter(
        [melhor["avaliacao"]],
        [melhor["valor_objetivo"]],
        marker="*",
        color="#f5b700",
        edgecolors="#222222",
        linewidths=1.0,
        s=250,
        zorder=7,
    )

    recordes_ids = set()
    rec_atual = -float("inf")
    for r in validos:
        if r["valor_objetivo"] > rec_atual + 1e-6:
            rec_atual = r["valor_objetivo"]
            recordes_ids.add(r["avaliacao"])

    for reg in validos:
        x = reg["avaliacao"]
        y = reg["valor_objetivo"]
        eh_melhor = x == melhor["avaliacao"]
        eh_recorde = x in recordes_ids
        if not (eh_melhor or eh_recorde or n_avals <= 22):
            continue

        if eh_melhor and obj_base is not None and abs(obj_base) > 1e-12:
            delta_pct = 100.0 * (y - obj_base) / abs(obj_base)
            texto_ponto = "{:.3e}\n({:+.1f}%)".format(y, delta_pct)
        else:
            texto_ponto = "{:.2e}".format(y)

        ax.annotate(
            texto_ponto,
            xy=(x, y),
            xytext=(0, 11 if eh_melhor else 7),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=7.6 if not eh_melhor else 8.6,
            fontweight="bold" if eh_melhor else "normal",
            color="#111111",
            bbox=(
                dict(boxstyle="round,pad=0.22", facecolor="#fff4cc", edgecolor="#c99700", alpha=0.95)
                if eh_melhor
                else None
            ),
            zorder=8,
        )

    y_topo = y_max_val + margem_y * 1.15
    y_texto_faixa = y_max_val + margem_y * 0.90
    ax.set_ylim(y_base_barra, y_topo)
    ax.set_xlim(min(avaliacoes) - 0.7, max(avaliacoes) + 0.7)

    for faixa in faixas:
        x_meio = 0.5 * (
            registros[faixa["inicio"]]["avaliacao"]
            + registros[faixa["fim"]]["avaliacao"]
        )
        nome_legivel, sigla = ROTULOS_FASES.get(
            faixa["fase"], (faixa["fase"], faixa["fase"])
        )
        rotulo_faixa = (
            sigla if (faixa["fim"] - faixa["inicio"] <= 1 and len(nome_legivel) > 10) else nome_legivel
        )
        cor_faixa = CORES_FASES.get(faixa["fase"], "#444444")
        ax.text(
            x_meio,
            y_texto_faixa,
            rotulo_faixa,
            ha="center",
            va="center",
            fontsize=8.0,
            fontweight="bold",
            color=cor_faixa,
            bbox=dict(
                boxstyle="round,pad=0.22",
                facecolor="#ffffff",
                edgecolor=cor_faixa,
                alpha=0.9,
                linewidth=0.8,
            ),
            zorder=6,
        )

    rotulos_x = []
    for reg in registros:
        _, rotulo_curto = _descrever_avaliacao(reg, reg_base)
        rotulos_x.append("Av {}\n{}".format(reg["avaliacao"], rotulo_curto))

    ax.set_xticks(avaliacoes)
    ax.set_xticklabels(rotulos_x, rotation=45, ha="right", fontsize=7.6 if n_avals > 25 else 8.5)
    ax.set_xlabel(
        "Avaliacao e Configuracao Geometrica (LxHxZ | nx x ny)",
        fontsize=10.5,
        fontweight="bold",
        labelpad=10,
    )
    ax.set_ylabel("Valor Objetivo (W/m)", fontsize=10.5, fontweight="bold")

    desc_melhor, _ = _descrever_avaliacao(melhor, reg_base)
    ax.set_title(
        "Historico de Otimizacao (valor_objetivo por avaliacao)\n"
        "Melhor resultado: Avaliacao {} ({}) = {:.2f}".format(
            melhor["avaliacao"], desc_melhor, melhor["valor_objetivo"]
        ),
        fontsize=12.0,
        fontweight="bold",
        pad=14,
    )
    ax.grid(True, axis="y", linestyle="--", alpha=0.35, zorder=0)

    fases_presentes = []
    for reg in registros:
        f = reg["fase"]
        if f not in fases_presentes:
            fases_presentes.append(f)

    handles_legenda, labels_legenda = ax.get_legend_handles_labels()
    for f in fases_presentes:
        handles_legenda.append(
            Patch(
                facecolor=CORES_FASES.get(f, "#7f7f7f"),
                edgecolor=CORES_FASES.get(f, "#7f7f7f"),
                alpha=0.6,
                label="{} ({})".format(
                    ROTULOS_FASES.get(f, (f, f))[0],
                    ROTULOS_FASES.get(f, (f, f))[1],
                ),
            )
        )
    ax.legend(
        handles=handles_legenda,
        title="Fase / Referencia",
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        borderaxespad=0.0,
        fontsize=8.5,
        title_fontsize=9.0,
        frameon=True,
    )

    fig.tight_layout()
    caminho_principal = os.path.join(diretorio_saida, "valor_objetivo_por_avaliacao.png")
    fig.savefig(caminho_principal, dpi=300, bbox_inches="tight")
    arquivos_gerados.append(caminho_principal)
    if not mostrar:
        plt.close(fig)

    params_disponiveis = [
        p for p in PARAMETROS_GEOMETRICOS
        if any(
            r.get(p) is not None and r.get("valor_objetivo") is not None
            for r in registros
        )
    ]

    if params_disponiveis:
        n_vars = len(params_disponiveis)
        n_cols = min(3, n_vars)
        n_linhas = int(math.ceil(n_vars / float(n_cols)))
        fig2, axes = plt.subplots(
            n_linhas, n_cols, figsize=(5.2 * n_cols, 3.8 * n_linhas), squeeze=False
        )
        axes_flat = [ax_item for linha in axes for ax_item in linha]

        for idx_p, param in enumerate(params_disponiveis):
            ax_p = axes_flat[idx_p]
            pontos = [
                r
                for r in registros
                if r.get(param) is not None and r.get("valor_objetivo") is not None
            ]
            xs = [r[param] for r in pontos]
            ys = [r["valor_objetivo"] for r in pontos]
            cor = CORES_PARAMETROS.get(param, "#1f77b4")
            nome_legivel, _, unidade = ROTULOS_PARAMETROS.get(param, (param, param, ""))

            ax_p.scatter(
                xs,
                ys,
                color=cor,
                alpha=0.72,
                edgecolors="#ffffff",
                linewidths=0.7,
                s=46,
                zorder=3,
            )
            if obj_base is not None:
                ax_p.axhline(obj_base, color="#555555", linestyle="--", linewidth=1.0, alpha=0.7)

            if melhor.get(param) is not None:
                ax_p.scatter(
                    [melhor[param]],
                    [melhor["valor_objetivo"]],
                    marker="*",
                    color="#f5b700",
                    edgecolors="#222222",
                    linewidths=0.9,
                    s=170,
                    zorder=5,
                )
                x_min_p, x_max_p = min(xs), max(xs)
                x_span_p = x_max_p - x_min_p
                if x_span_p > 0 and (melhor[param] - x_min_p) / x_span_p < 0.2:
                    ha_p, dx_p = "left", 4
                elif x_span_p > 0 and (x_max_p - melhor[param]) / x_span_p < 0.2:
                    ha_p, dx_p = "right", -4
                else:
                    ha_p, dx_p = "center", 0

                ax_p.annotate(
                    "Av {}: {:.2e}".format(melhor["avaliacao"], melhor["valor_objetivo"]),
                    xy=(melhor[param], melhor["valor_objetivo"]),
                    xytext=(dx_p, 8),
                    textcoords="offset points",
                    ha=ha_p,
                    va="bottom",
                    fontsize=7.8,
                    fontweight="bold",
                )

            xlabel = "{} ({})".format(nome_legivel, unidade) if unidade else nome_legivel
            ax_p.set_xlabel(xlabel, fontsize=9.5, fontweight="bold")
            ax_p.set_ylabel("valor_objetivo (W/m)", fontsize=9.0)
            ax_p.set_title(nome_legivel, fontsize=10.5, fontweight="bold", color=cor)
            ax_p.grid(True, linestyle="--", alpha=0.35)
            y_span = max(max(ys) - min(ys), abs(max(ys)) * 0.08, 1.0)
            ax_p.set_ylim(min(ys) - y_span * 0.25, max(ys) + y_span * 0.35)

        for idx_extra in range(n_vars, len(axes_flat)):
            axes_flat[idx_extra].axis("off")

        fig2.suptitle(
            "Distribuicao de valor_objetivo por Variavel Geometrica",
            fontsize=13.0,
            fontweight="bold",
        )
        fig2.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
        caminho_painel = os.path.join(diretorio_saida, "valor_objetivo_por_variavel.png")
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
            "Plota valor_objetivo em funcao de avaliacao a partir do CSV "
            "do historico de otimizacao."
        )
    )
    parser.add_argument(
        "caminho_csv",
        nargs="?",
        default=None,
        help="Caminho do CSV gerado pela otimizacao.",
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