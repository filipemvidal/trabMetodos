# -*- coding: utf-8 -*-
from __future__ import division

import csv
import datetime
import itertools
import json
import math
import os
import sys
import time

from constantes import CONSTANTES
from entrada_parametros import EntradaParametros


NOMES_PARAMETROS = (
    "largura",
    "altura",
    "comprimento",
    "furos_na_linha",
    "furos_na_coluna",
    "diametro_tubo_frio",
    "diametro_tubo_quente",
)

PARAMETROS_INTEIROS = ("furos_na_linha", "furos_na_coluna")

COLUNAS_CSV = (
    "indice_caso",
    "estrategia",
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
    "status",
    "reutilizado_cache",
    "Q_medio",
    "Q_quente",
    "Q_frio",
    "T_media_quente",
    "T_media_frio",
    "massa_solido",
    "volume_solido",
    "volume_total",
    "fracao_solido",
    "Q_por_massa",
    "Q_por_volume",
    "erro_balanco_energia",
    "delta_Q_percentual",
    "delta_massa_percentual",
    "num_elementos_total",
    "num_nos_total",
    "tempo_execucao_s",
    "observacao",
)


def _garantir_diretorio(caminho):
    if caminho and not os.path.isdir(caminho):
        os.makedirs(caminho)


def _abrir_csv_escrita(caminho):
    if sys.version_info[0] >= 3:
        return open(caminho, "w", newline="")
    return open(caminho, "wb")


def _eh_numero_finito(valor):
    if valor is None:
        return False
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return False
    return not math.isnan(numero) and not math.isinf(numero)


def _normalizar_parametros(parametros):
    normalizado = {}
    for nome in NOMES_PARAMETROS:
        if nome in PARAMETROS_INTEIROS:
            normalizado[nome] = int(round(float(parametros[nome])))
        else:
            normalizado[nome] = float(parametros[nome])
    return normalizado


def _chave_cache(parametros):
    chave = []
    for nome in NOMES_PARAMETROS:
        valor = parametros[nome]
        if nome in PARAMETROS_INTEIROS:
            chave.append(int(valor))
        else:
            chave.append(round(float(valor), 6))
    return tuple(chave)


def _validar_configuracao(parametros):
    matriz_secoes = EntradaParametros.gerar_matriz_padrao(
        parametros["furos_na_linha"],
        parametros["furos_na_coluna"],
    )
    erro = EntradaParametros.validar_geometria(
        parametros["largura"],
        parametros["altura"],
        parametros["comprimento"],
        parametros["furos_na_linha"],
        parametros["furos_na_coluna"],
        parametros["diametro_tubo_frio"],
        parametros["diametro_tubo_quente"],
        matriz_secoes,
    )
    if erro:
        return False, erro, matriz_secoes

    tipos_presentes = set(valor for linha in matriz_secoes for valor in linha)
    if 0 not in tipos_presentes or 1 not in tipos_presentes:
        return (
            False,
            "A grade deve conter pelo menos um tubo frio e um tubo quente.",
            matriz_secoes,
        )

    return True, "", matriz_secoes


class EstudoParametrico:
    def __init__(
        self,
        executar_simulacao=None,
        configuracao=None,
        parametros_base=None,
        diretorio_saida="resultados_parametrico",
        manter_odb=False,
        gerar_graficos=True,
    ):
        self.executar_simulacao = executar_simulacao
        self.configuracao = (
            dict(CONSTANTES["ESTUDO_PARAMETRICO"])
            if configuracao is None
            else dict(configuracao)
        )
        base_origem = (
            CONSTANTES["PARAMETROS_PADRAO"]
            if parametros_base is None
            else parametros_base
        )
        self.parametros_base = _normalizar_parametros(base_origem)
        self.diretorio_saida = diretorio_saida
        self.manter_odb = bool(manter_odb)
        self.gerar_graficos = bool(gerar_graficos)

        self.estrategia = str(
            self.configuracao.get("estrategia", "univariado")
        ).strip().lower()
        self.valores_parametros = dict(self.configuracao.get("valores", {}))

        self.caminho_csv = os.path.join(
            self.diretorio_saida, "estudo_parametrico_resultados.csv"
        )
        self.caminho_json = os.path.join(
            self.diretorio_saida, "estudo_parametrico_resumo.json"
        )

        self._cache_resultados = {}
        self._contador_simulacoes = 0
        self.registros = []
        self.resultado_base = None

    def _obter_executor(self):
        if self.executar_simulacao is not None:
            return self.executar_simulacao
        from main import executar_simulacao

        self.executar_simulacao = executar_simulacao
        return self.executar_simulacao

    def _montar_plano_casos(self):
        casos = []

        if self.estrategia == "univariado":
            casos.append(("base", "base", dict(self.parametros_base)))

            ordem_parametros = [
                nome for nome in NOMES_PARAMETROS if nome in self.valores_parametros
            ]
            for nome in self.valores_parametros:
                if nome not in ordem_parametros and nome in NOMES_PARAMETROS:
                    ordem_parametros.append(nome)

            for nome in ordem_parametros:
                lista_valores = self.valores_parametros.get(nome, [])
                for valor in lista_valores:
                    candidato = dict(self.parametros_base)
                    candidato[nome] = (
                        int(round(float(valor)))
                        if nome in PARAMETROS_INTEIROS
                        else float(valor)
                    )
                    casos.append((nome, candidato[nome], candidato))

        elif self.estrategia == "fatorial":
            nomes_ativos = [
                nome
                for nome in NOMES_PARAMETROS
                if nome in self.valores_parametros and self.valores_parametros[nome]
            ]
            if not nomes_ativos:
                casos.append(("base", "base", dict(self.parametros_base)))
                return casos

            listas_valores = []
            for nome in nomes_ativos:
                valores_norm = [
                    int(round(float(v))) if nome in PARAMETROS_INTEIROS else float(v)
                    for v in self.valores_parametros[nome]
                ]
                listas_valores.append(valores_norm)

            for combinacao in itertools.product(*listas_valores):
                candidato = dict(self.parametros_base)
                for nome, valor in zip(nomes_ativos, combinacao):
                    candidato[nome] = valor
                casos.append(("fatorial", "combinacao", candidato))
        else:
            raise ValueError(
                "Estrategia de estudo parametrico invalida: '{}'. "
                "Use 'univariado' ou 'fatorial'.".format(self.estrategia)
            )

        return casos

    def _criar_registro_vazio(
        self, indice_caso, parametro_variado, valor_variado, parametros
    ):
        registro = {
            "indice_caso": indice_caso,
            "estrategia": self.estrategia,
            "parametro_variado": parametro_variado,
            "valor_variado": valor_variado,
            "total_tubos": parametros["furos_na_linha"] * parametros["furos_na_coluna"],
            "status": "pendente",
            "reutilizado_cache": False,
            "Q_medio": None,
            "Q_quente": None,
            "Q_frio": None,
            "T_media_quente": None,
            "T_media_frio": None,
            "massa_solido": None,
            "volume_solido": None,
            "volume_total": None,
            "fracao_solido": None,
            "Q_por_massa": None,
            "Q_por_volume": None,
            "erro_balanco_energia": None,
            "delta_Q_percentual": None,
            "delta_massa_percentual": None,
            "num_elementos_total": None,
            "num_nos_total": None,
            "tempo_execucao_s": 0.0,
            "observacao": "",
        }
        for nome in NOMES_PARAMETROS:
            registro[nome] = parametros[nome]
        return registro

    def _preencher_metricas(self, registro, resultados, tempo_execucao):
        q_medio = resultados.get("Q_medio")
        massa_solido = resultados.get("massa_solido")
        volume_total = resultados.get("volume_total")

        registro["Q_medio"] = q_medio
        registro["Q_quente"] = resultados.get("Q_quente")
        registro["Q_frio"] = resultados.get("Q_frio")
        registro["T_media_quente"] = resultados.get("T_media_quente")
        registro["T_media_frio"] = resultados.get("T_media_frio")
        registro["massa_solido"] = massa_solido
        registro["volume_solido"] = resultados.get("volume_solido")
        registro["volume_total"] = volume_total
        registro["fracao_solido"] = resultados.get("fracao_solido")
        registro["erro_balanco_energia"] = resultados.get("erro_balanco_energia")
        registro["num_elementos_total"] = resultados.get("num_elementos_total")
        registro["num_nos_total"] = resultados.get("num_nos_total")
        registro["tempo_execucao_s"] = round(float(tempo_execucao), 3)

        if _eh_numero_finito(q_medio) and _eh_numero_finito(massa_solido) and massa_solido > 0.0:
            registro["Q_por_massa"] = q_medio / float(massa_solido)
        if _eh_numero_finito(q_medio) and _eh_numero_finito(volume_total) and volume_total > 0.0:
            registro["Q_por_volume"] = q_medio / float(volume_total)

        if self.resultado_base is not None:
            q_base = self.resultado_base.get("Q_medio")
            m_base = self.resultado_base.get("massa_solido")
            if _eh_numero_finito(q_medio) and _eh_numero_finito(q_base) and abs(q_base) > 1e-12:
                registro["delta_Q_percentual"] = 100.0 * (q_medio - q_base) / float(q_base)
            if _eh_numero_finito(massa_solido) and _eh_numero_finito(m_base) and abs(m_base) > 1e-12:
                registro["delta_massa_percentual"] = (
                    100.0 * (massa_solido - m_base) / float(m_base)
                )

    def _avaliar_caso(self, indice_caso, total_casos, parametro_variado, valor_variado, parametros):
        registro = self._criar_registro_vazio(
            indice_caso, parametro_variado, valor_variado, parametros
        )
        chave = _chave_cache(parametros)

        if chave in self._cache_resultados:
            cached = self._cache_resultados[chave]
            registro["status"] = cached["status"]
            registro["reutilizado_cache"] = True
            registro["observacao"] = cached["observacao"]
            if cached["resultados"] is not None:
                self._preencher_metricas(registro, cached["resultados"], 0.0)
            print(
                "[Parametrico {}/{}] {}={} -> reutilizado do cache (status: {})".format(
                    indice_caso,
                    total_casos,
                    parametro_variado,
                    valor_variado,
                    registro["status"],
                )
            )
            return registro

        valido, erro_validacao, matriz_secoes = _validar_configuracao(parametros)
        if not valido:
            registro["status"] = "invalido"
            registro["observacao"] = erro_validacao
            self._cache_resultados[chave] = {
                "status": "invalido",
                "resultados": None,
                "observacao": erro_validacao,
            }
            print(
                "[Parametrico {}/{}] {}={} -> INVALIDO: {}".format(
                    indice_caso,
                    total_casos,
                    parametro_variado,
                    valor_variado,
                    erro_validacao,
                )
            )
            return registro

        self._contador_simulacoes += 1
        sufixo = "{:03d}".format(self._contador_simulacoes)
        nome_modelo = "ModPar_{}".format(sufixo)
        nome_peca = "PecaPar_{}".format(sufixo)
        nome_job = "JobPar_{}".format(sufixo)

        print(
            "\n[Parametrico {}/{}] Executando {}={} (job: {})...".format(
                indice_caso, total_casos, parametro_variado, valor_variado, nome_job
            )
        )

        inicio = time.time()
        try:
            executor = self._obter_executor()
            simulacao = executor(
                largura=parametros["largura"],
                altura=parametros["altura"],
                comprimento=parametros["comprimento"],
                furos_na_linha=parametros["furos_na_linha"],
                furos_na_coluna=parametros["furos_na_coluna"],
                diametro_tubo_frio=parametros["diametro_tubo_frio"],
                diametro_tubo_quente=parametros["diametro_tubo_quente"],
                matriz_secoes=matriz_secoes,
                nome_modelo=nome_modelo,
                nome_peca=nome_peca,
                nome_job=nome_job,
                retornar_simulacao=True,
                abrir_visualizacao=False,
                limpar_mdb=True,
                limpar_arquivos_job=True,
                manter_odb=self.manter_odb,
            )
            duracao = time.time() - inicio
            if simulacao is None or simulacao.resultados is None:
                raise RuntimeError("Simulacao concluida sem resultados disponiveis.")

            resultados = simulacao.resultados
            if self.resultado_base is None and parametro_variado == "base":
                self.resultado_base = dict(resultados)

            registro["status"] = "ok"
            self._preencher_metricas(registro, resultados, duracao)
            self._cache_resultados[chave] = {
                "status": "ok",
                "resultados": dict(resultados),
                "observacao": "",
            }
            print(
                "  -> OK ({:.1f}s) | Q_medio={:.2f} W | massa={:.2f} kg | "
                "T_q={:.2f} | T_f={:.2f}".format(
                    duracao,
                    registro["Q_medio"],
                    registro["massa_solido"],
                    registro["T_media_quente"],
                    registro["T_media_frio"],
                )
            )
        except Exception as erro:
            duracao = time.time() - inicio
            mensagem_erro = str(erro)
            registro["status"] = "erro"
            registro["tempo_execucao_s"] = round(float(duracao), 3)
            registro["observacao"] = mensagem_erro
            self._cache_resultados[chave] = {
                "status": "erro",
                "resultados": None,
                "observacao": mensagem_erro,
            }
            print(
                "  -> ERRO ({:.1f}s): {}".format(duracao, mensagem_erro)
            )

        return registro

    def _salvar_csv(self):
        _garantir_diretorio(self.diretorio_saida)
        arquivo = _abrir_csv_escrita(self.caminho_csv)
        try:
            escritor = csv.writer(arquivo)
            escritor.writerow(COLUNAS_CSV)
            for registro in self.registros:
                escritor.writerow([registro.get(col, "") for col in COLUNAS_CSV])
        finally:
            arquivo.close()

    def _calcular_sensibilidade(self):
        sensibilidade = {}
        q_base = (
            self.resultado_base.get("Q_medio")
            if self.resultado_base is not None
            else None
        )
        m_base = (
            self.resultado_base.get("massa_solido")
            if self.resultado_base is not None
            else None
        )

        if self.estrategia != "univariado":
            return sensibilidade

        for nome in NOMES_PARAMETROS:
            pontos = [
                r
                for r in self.registros
                if r["parametro_variado"] == nome and r["status"] == "ok"
            ]
            if not pontos:
                continue

            pontos_ordenados = sorted(pontos, key=lambda r: float(r[nome]))
            valores_q = [r["Q_medio"] for r in pontos_ordenados if _eh_numero_finito(r["Q_medio"])]
            valores_m = [
                r["massa_solido"]
                for r in pontos_ordenados
                if _eh_numero_finito(r["massa_solido"])
            ]
            valores_q_m = [
                r["Q_por_massa"]
                for r in pontos_ordenados
                if _eh_numero_finito(r["Q_por_massa"])
            ]

            if not valores_q or not valores_m:
                continue

            amp_q = max(valores_q) - min(valores_q)
            amp_m = max(valores_m) - min(valores_m)
            amp_q_pct = (
                100.0 * amp_q / abs(q_base)
                if _eh_numero_finito(q_base) and abs(q_base) > 1e-12
                else None
            )
            amp_m_pct = (
                100.0 * amp_m / abs(m_base)
                if _eh_numero_finito(m_base) and abs(m_base) > 1e-12
                else None
            )

            sensibilidade[nome] = {
                "num_pontos_validos": len(pontos_ordenados),
                "valores_testados": [r[nome] for r in pontos_ordenados],
                "Q_medio_min": min(valores_q),
                "Q_medio_max": max(valores_q),
                "Q_medio_amplitude": amp_q,
                "Q_medio_amplitude_pct_base": amp_q_pct,
                "massa_solido_min": min(valores_m),
                "massa_solido_max": max(valores_m),
                "massa_solido_amplitude": amp_m,
                "massa_solido_amplitude_pct_base": amp_m_pct,
                "Q_por_massa_min": min(valores_q_m) if valores_q_m else None,
                "Q_por_massa_max": max(valores_q_m) if valores_q_m else None,
            }

        return sensibilidade

    def _gerar_graficos(self, sensibilidade):
        arquivos_gerados = []
        if not self.gerar_graficos or self.estrategia != "univariado":
            return arquivos_gerados

        try:
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
        except Exception as erro:
            print(
                "\nAviso: matplotlib indisponivel neste ambiente ({}). "
                "Os dados foram salvos em CSV/JSON para plotagem externa.".format(erro)
            )
            return arquivos_gerados

        _garantir_diretorio(self.diretorio_saida)

        for nome in NOMES_PARAMETROS:
            pontos = sorted(
                [
                    r
                    for r in self.registros
                    if r["parametro_variado"] == nome and r["status"] == "ok"
                ],
                key=lambda r: float(r[nome]),
            )
            if len(pontos) < 2:
                continue

            xs = [r[nome] for r in pontos]
            qs = [r["Q_medio"] for r in pontos]
            ms = [r["massa_solido"] for r in pontos]
            tqs = [r["T_media_quente"] for r in pontos]
            tfs = [r["T_media_frio"] for r in pontos]

            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

            cor_q = "#1f77b4"
            cor_m = "#d62728"
            l1 = ax1.plot(xs, qs, marker="o", color=cor_q, label="Q_medio (W)")
            ax1.set_xlabel(nome)
            ax1.set_ylabel("Taxa de calor Q_medio (W)", color=cor_q)
            ax1.tick_params(axis="y", labelcolor=cor_q)
            ax1.grid(True, linestyle="--", alpha=0.4)

            ax1_dir = ax1.twinx()
            l2 = ax1_dir.plot(
                xs, ms, marker="s", linestyle="--", color=cor_m, label="Massa solido (kg)"
            )
            ax1_dir.set_ylabel("Massa do solido (kg)", color=cor_m)
            ax1_dir.tick_params(axis="y", labelcolor=cor_m)

            linhas = l1 + l2
            rotulos = [l.get_label() for l in linhas]
            ax1.legend(linhas, rotulos, loc="best")
            ax1.set_title("Calor e Massa vs {}".format(nome))

            ax2.plot(xs, tqs, marker="o", color="#d95f02", label="T_media_quente")
            ax2.plot(xs, tfs, marker="^", color="#1b9e77", label="T_media_frio")
            ax2.set_xlabel(nome)
            ax2.set_ylabel("Temperatura media de saida")
            ax2.grid(True, linestyle="--", alpha=0.4)
            ax2.legend(loc="best")
            ax2.set_title("Temperaturas de Saida vs {}".format(nome))

            fig.tight_layout()
            caminho_fig = os.path.join(
                self.diretorio_saida, "sensibilidade_{}.png".format(nome)
            )
            fig.savefig(caminho_fig, dpi=150)
            plt.close(fig)
            arquivos_gerados.append(caminho_fig)

        if sensibilidade:
            nomes_ord = sorted(
                sensibilidade.keys(),
                key=lambda k: sensibilidade[k].get("Q_medio_amplitude_pct_base") or 0.0,
                reverse=True,
            )
            amp_q_pct = [
                sensibilidade[k].get("Q_medio_amplitude_pct_base") or 0.0
                for k in nomes_ord
            ]
            amp_m_pct = [
                sensibilidade[k].get("massa_solido_amplitude_pct_base") or 0.0
                for k in nomes_ord
            ]

            posicoes = list(range(len(nomes_ord)))
            largura_barra = 0.38
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.bar(
                [p - largura_barra / 2.0 for p in posicoes],
                amp_q_pct,
                width=largura_barra,
                label="Amplitude Q_medio (% do base)",
                color="#1f77b4",
            )
            ax.bar(
                [p + largura_barra / 2.0 for p in posicoes],
                amp_m_pct,
                width=largura_barra,
                label="Amplitude Massa Solido (% do base)",
                color="#d62728",
            )
            ax.set_xticks(posicoes)
            ax.set_xticklabels(nomes_ord, rotation=25, ha="right")
            ax.set_ylabel("Variacao relativa (% do caso base)")
            ax.set_title("Ranking de Sensibilidade dos Parametros Geometricos")
            ax.grid(True, axis="y", linestyle="--", alpha=0.4)
            ax.legend(loc="best")
            fig.tight_layout()

            caminho_ranking = os.path.join(
                self.diretorio_saida, "sensibilidade_ranking.png"
            )
            fig.savefig(caminho_ranking, dpi=150)
            plt.close(fig)
            arquivos_gerados.append(caminho_ranking)

        return arquivos_gerados

    def _imprimir_resumo(self, sensibilidade, tempo_total):
        total = len(self.registros)
        ok = sum(1 for r in self.registros if r["status"] == "ok")
        invalidos = sum(1 for r in self.registros if r["status"] == "invalido")
        erros = sum(1 for r in self.registros if r["status"] == "erro")

        print("\n" + "=" * 78)
        print("RESUMO DO ESTUDO PARAMETRICO ({})".format(self.estrategia.upper()))
        print("=" * 78)
        print(
            "Casos planejados: {} | Validos: {} | Invalidos: {} | Erros: {} | "
            "Simulacoes executadas: {} | Tempo total: {:.1f}s".format(
                total, ok, invalidos, erros, self._contador_simulacoes, tempo_total
            )
        )

        if sensibilidade:
            print(
                "\n{:<22} {:>14} {:>12} {:>14} {:>12}".format(
                    "Parametro",
                    "Amp Q_medio",
                    "Amp Q (%)",
                    "Amp Massa",
                    "Amp m (%)",
                )
            )
            print("-" * 78)
            nomes_ord = sorted(
                sensibilidade.keys(),
                key=lambda k: sensibilidade[k].get("Q_medio_amplitude_pct_base") or 0.0,
                reverse=True,
            )
            for nome in nomes_ord:
                info = sensibilidade[nome]
                q_pct = info.get("Q_medio_amplitude_pct_base")
                m_pct = info.get("massa_solido_amplitude_pct_base")
                print(
                    "{:<22} {:>14.2f} {:>11.2f}% {:>14.2f} {:>11.2f}%".format(
                        nome,
                        info["Q_medio_amplitude"],
                        q_pct if q_pct is not None else 0.0,
                        info["massa_solido_amplitude"],
                        m_pct if m_pct is not None else 0.0,
                    )
                )

        print("\nArquivos salvos:")
        print("  - CSV:  {}".format(os.path.abspath(self.caminho_csv)))
        print("  - JSON: {}".format(os.path.abspath(self.caminho_json)))
        print("=" * 78)

    def executar(self):
        inicio_total = time.time()
        _garantir_diretorio(self.diretorio_saida)

        casos = self._montar_plano_casos()
        total_casos = len(casos)

        print("\n" + "=" * 78)
        print(
            "INICIANDO ESTUDO PARAMETRICO | Estrategia: {} | Casos: {}".format(
                self.estrategia, total_casos
            )
        )
        print("=" * 78)

        self.registros = []
        for indice, (parametro_variado, valor_variado, parametros) in enumerate(casos, 1):
            registro = self._avaliar_caso(
                indice, total_casos, parametro_variado, valor_variado, parametros
            )
            self.registros.append(registro)
            self._salvar_csv()

        tempo_total = time.time() - inicio_total
        sensibilidade = self._calcular_sensibilidade()
        graficos = self._gerar_graficos(sensibilidade)

        resumo = {
            "data_execucao": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "estrategia": self.estrategia,
            "parametros_base": self.parametros_base,
            "resultado_base": {
                "Q_medio": self.resultado_base.get("Q_medio") if self.resultado_base else None,
                "massa_solido": self.resultado_base.get("massa_solido") if self.resultado_base else None,
                "T_media_quente": self.resultado_base.get("T_media_quente") if self.resultado_base else None,
                "T_media_frio": self.resultado_base.get("T_media_frio") if self.resultado_base else None,
            },
            "total_casos": total_casos,
            "simulacoes_executadas": self._contador_simulacoes,
            "tempo_total_s": round(tempo_total, 3),
            "sensibilidade": sensibilidade,
            "caminho_csv": os.path.abspath(self.caminho_csv),
            "graficos": [os.path.abspath(g) for g in graficos],
        }

        with open(self.caminho_json, "w") as arquivo_json:
            json.dump(resumo, arquivo_json, indent=2, sort_keys=True)

        self._imprimir_resumo(sensibilidade, tempo_total)
        resumo["registros"] = self.registros
        return resumo