from __future__ import division

import csv
import datetime
import json
import math
import os
import random
import sys
import time

from constantes import CONSTANTES
from entrada_parametros import EntradaParametros

NOMES_VARIAVEIS = (
    "largura",
    "altura",
    "comprimento",
    "furos_na_linha",
    "furos_na_coluna",
    "diametro_tubo_frio",
    "diametro_tubo_quente",
)

VARIAVEIS_DIMENSAO_SOLIDO = ("largura", "altura", "comprimento")
VARIAVEIS_DIAMETRO = ("diametro_tubo_frio", "diametro_tubo_quente")

COLUNAS_HISTORICO_CSV = (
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
    "Q_por_comprimento",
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
    "num_elementos_total",
    "tempo_execucao_s",
    "observacao",
)


def _garantir_diretorio(caminho):
    if caminho and not os.path.isdir(caminho):
        os.makedirs(caminho)


def _abrir_csv_escrita(caminho):
    if sys.version_info[0] >= 3:
        return open(caminho, "w", newline="", encoding="utf-8")
    return open(caminho, "wb")


def _eh_numero_finito(valor):
    if valor is None:
        return False
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return False
    return not math.isnan(numero) and not math.isinf(numero)


class OtimizadorTrocadorCalor:
    def __init__(
        self,
        executar_simulacao=None,
        configuracao=None,
        parametros_iniciais=None,
        diretorio_saida="resultados_otimizacao",
        manter_odb_finais=True,
        gerar_graficos=True,
    ):
        self.executar_simulacao = executar_simulacao
        self.configuracao = (
            dict(CONSTANTES["OTIMIZACAO"])
            if configuracao is None
            else dict(configuracao)
        )
        self.variaveis_config = dict(self.configuracao["variaveis"])
        self.tolerancias = dict(self.configuracao.get("tolerancias", {}))
        self.tol_objetivo = float(self.tolerancias.get("funcao_objetivo", 1e-4))
        self.tol_variaveis = float(self.tolerancias.get("variaveis", 1e-3))
        self.tol_restricoes = float(self.tolerancias.get("restricoes", 1e-4))
        self.max_iteracoes = int(self.configuracao.get("max_iteracoes", 50))
        self.max_avaliacoes = int(self.configuracao.get("max_avaliacoes", 200))
        self.semente_aleatoria = int(self.configuracao.get("semente_aleatoria", 42))
        self.rng = random.Random(self.semente_aleatoria)

        cfg_reduzido = dict(self.configuracao.get("espaco_reduzido", {}))
        self.espaco_reduzido_ativo = bool(cfg_reduzido.get("ativo", False))
        self.fixar_dimensoes_no_maximo = bool(
            cfg_reduzido.get("fixar_dimensoes_no_maximo", True)
        )
        self.diametros_independentes = bool(
            cfg_reduzido.get("diametros_independentes", True)
        )
        self.expandir_diametros_ate_limite = bool(
            cfg_reduzido.get("expandir_diametros_ate_limite", True)
        )
        self.respeitar_teto_diametro_config = bool(
            cfg_reduzido.get("respeitar_teto_diametro_config", False)
        )
        self.explorar_simetria_grade = bool(
            cfg_reduzido.get("explorar_simetria_grade", True)
        )

        variaveis_ativas = []
        for nome in NOMES_VARIAVEIS:
            if (
                self.espaco_reduzido_ativo
                and self.fixar_dimensoes_no_maximo
                and nome in VARIAVEIS_DIMENSAO_SOLIDO
            ):
                continue
            if (
                self.espaco_reduzido_ativo
                and not self.diametros_independentes
                and nome in VARIAVEIS_DIAMETRO
            ):
                continue
            variaveis_ativas.append(nome)
        self.variaveis_ativas = tuple(variaveis_ativas)

        objetivo_cfg = dict(self.configuracao.get("objetivo", {}))
        self.metrica_objetivo = objetivo_cfg.get("metrica", "Q_por_comprimento")
        self.unidade_objetivo = objetivo_cfg.get("unidade", "W/m")
        self.sentido_objetivo = objetivo_cfg.get("sentido", "maximizar")

        base_origem = (
            CONSTANTES["PARAMETROS_PADRAO"]
            if parametros_iniciais is None
            else parametros_iniciais
        )
        # Mantem o modelo inicial original para comparacao justa
        self.parametros_iniciais = self._normalizar_candidato(
            base_origem, aplicar_reducao=False
        )

        self.diretorio_saida = diretorio_saida
        self.manter_odb_finais = bool(manter_odb_finais)
        self.gerar_graficos = bool(gerar_graficos)

        self.caminho_historico_csv = os.path.join(
            self.diretorio_saida, "otimizacao_historico.csv"
        )
        self.caminho_comparacao_csv = os.path.join(
            self.diretorio_saida, "otimizacao_comparacao.csv"
        )
        self.caminho_resumo_json = os.path.join(
            self.diretorio_saida, "otimizacao_resumo.json"
        )

        self.q_por_comprimento_referencia = None
        self.q_referencia = None
        self.registro_inicial = None
        self.melhor_registro = None
        self.historico = []
        self._cache_avaliacoes = {}
        self._total_avaliacoes = 0

    def _obter_executor(self):
        if self.executar_simulacao is not None:
            return self.executar_simulacao
        from main import executar_simulacao

        self.executar_simulacao = executar_simulacao
        return self.executar_simulacao

    def _eh_inteira(self, nome):
        return self.variaveis_config[nome].get("tipo") == "int"

    def _ignorar_teto_diametro(self, aplicar_reducao):
        return (
            aplicar_reducao
            and self.espaco_reduzido_ativo
            and not self.respeitar_teto_diametro_config
        )

    def _pode_usar_simetria_grade(self, candidato=None):
        if not (self.espaco_reduzido_ativo and self.explorar_simetria_grade):
            return False
        min_nx = int(self.variaveis_config["furos_na_linha"]["min"])
        max_nx = int(self.variaveis_config["furos_na_linha"]["max"])
        min_ny = int(self.variaveis_config["furos_na_coluna"]["min"])
        max_ny = int(self.variaveis_config["furos_na_coluna"]["max"])
        if min_nx != min_ny or max_nx != max_ny:
            return False
        if candidato is not None:
            return (
                abs(float(candidato["largura"]) - float(candidato["altura"])) <= 1e-9
            )
        if not self.fixar_dimensoes_no_maximo:
            return False
        return (
            abs(
                float(self.variaveis_config["largura"]["max"])
                - float(self.variaveis_config["altura"]["max"])
            )
            <= 1e-9
        )

    def _calcular_diametro_igual_maximo(self, largura, altura, nx, ny):
        gap_min = float(CONSTANTES["GAP_MINIMO"])
        margem = max(1e-4, self.tol_restricoes)
        d_max_x = (float(largura) - gap_min * (int(nx) + 1)) / float(nx) - margem
        d_max_y = (float(altura) - gap_min * (int(ny) + 1)) / float(ny) - margem
        return round(min(d_max_x, d_max_y), 6)

    def _normalizar_candidato(self, candidato, aplicar_reducao=True):
        normalizado = {}
        ignorar_teto_d = self._ignorar_teto_diametro(aplicar_reducao)

        for nome in NOMES_VARIAVEIS:
            limites = self.variaveis_config[nome]
            val_min = float(limites["min"])
            val_max = float(limites["max"])
            valor = float(candidato[nome])

            if ignorar_teto_d and nome in VARIAVEIS_DIAMETRO:
                valor = max(val_min, valor)
            else:
                valor = max(val_min, min(val_max, valor))

            if self._eh_inteira(nome):
                normalizado[nome] = int(round(valor))
            else:
                normalizado[nome] = round(valor, 6)

        if aplicar_reducao and self.espaco_reduzido_ativo:
            if self.fixar_dimensoes_no_maximo:
                for nome_dim in VARIAVEIS_DIMENSAO_SOLIDO:
                    normalizado[nome_dim] = round(
                        float(self.variaveis_config[nome_dim]["max"]), 6
                    )

            if self._pode_usar_simetria_grade(normalizado):
                nx = normalizado["furos_na_linha"]
                ny = normalizado["furos_na_coluna"]
                if nx > ny:
                    normalizado["furos_na_linha"] = ny
                    normalizado["furos_na_coluna"] = nx

            if not self.diametros_independentes:
                d_max_geom = self._calcular_diametro_igual_maximo(
                    normalizado["largura"],
                    normalizado["altura"],
                    normalizado["furos_na_linha"],
                    normalizado["furos_na_coluna"],
                )
                for nome_d in VARIAVEIS_DIAMETRO:
                    d_min_var = float(self.variaveis_config[nome_d]["min"])
                    d_alvo = d_max_geom
                    if self.respeitar_teto_diametro_config:
                        d_alvo = min(
                            float(self.variaveis_config[nome_d]["max"]), d_alvo
                        )
                    normalizado[nome_d] = round(max(d_min_var, d_alvo), 6)

        return normalizado

    def _chave_candidato(self, candidato):
        return tuple(
            (
                int(candidato[nome])
                if self._eh_inteira(nome)
                else round(float(candidato[nome]), 5)
            )
            for nome in NOMES_VARIAVEIS
        )

    def _validar_candidato(self, candidato, aplicar_reducao=True):
        ignorar_teto_d = self._ignorar_teto_diametro(aplicar_reducao)

        for nome in NOMES_VARIAVEIS:
            limites = self.variaveis_config[nome]
            valor = candidato[nome]
            abaixo_min = valor < limites["min"] - self.tol_restricoes
            acima_max = (not (ignorar_teto_d and nome in VARIAVEIS_DIAMETRO)) and (
                valor > limites["max"] + self.tol_restricoes
            )
            if abaixo_min or acima_max:
                return (
                    False,
                    "Variavel '{}' fora dos limites [{}, {}].".format(
                        nome, limites["min"], limites["max"]
                    ),
                    None,
                )

        matriz_secoes = EntradaParametros.gerar_matriz_padrao(
            candidato["furos_na_linha"],
            candidato["furos_na_coluna"],
        )
        tipos_presentes = set(valor for linha in matriz_secoes for valor in linha)
        if 0 not in tipos_presentes or 1 not in tipos_presentes:
            return (
                False,
                "A grade {}x{} nao possui simultaneamente tubos quentes e frios.".format(
                    candidato["furos_na_linha"], candidato["furos_na_coluna"]
                ),
                matriz_secoes,
            )

        erro_geom = EntradaParametros.validar_geometria(
            candidato["largura"],
            candidato["altura"],
            candidato["comprimento"],
            candidato["furos_na_linha"],
            candidato["furos_na_coluna"],
            candidato["diametro_tubo_frio"],
            candidato["diametro_tubo_quente"],
            matriz_secoes,
        )
        if erro_geom:
            return False, erro_geom, matriz_secoes

        return True, "", matriz_secoes

    def _validar_par_diametros(self, cand, df, dq, matriz_secoes):
        d_min_f = float(self.variaveis_config["diametro_tubo_frio"]["min"])
        d_min_q = float(self.variaveis_config["diametro_tubo_quente"]["min"])
        if df < d_min_f - 1e-9 or dq < d_min_q - 1e-9:
            return False
        if self.respeitar_teto_diametro_config:
            d_max_f = float(self.variaveis_config["diametro_tubo_frio"]["max"])
            d_max_q = float(self.variaveis_config["diametro_tubo_quente"]["max"])
            if df > d_max_f + 1e-9 or dq > d_max_q + 1e-9:
                return False

        erro = EntradaParametros.validar_geometria(
            cand["largura"],
            cand["altura"],
            cand["comprimento"],
            cand["furos_na_linha"],
            cand["furos_na_coluna"],
            df,
            dq,
            matriz_secoes,
        )
        return not erro

    def _ajustar_diametros_proporcionalmente(self, cand, permitir_expansao=False):
        nx = int(cand["furos_na_linha"])
        ny = int(cand["furos_na_coluna"])
        if nx * ny < 2:
            return False

        matriz_secoes = EntradaParametros.gerar_matriz_padrao(nx, ny)
        d_min_f = float(self.variaveis_config["diametro_tubo_frio"]["min"])
        d_min_q = float(self.variaveis_config["diametro_tubo_quente"]["min"])
        df = max(d_min_f, float(cand["diametro_tubo_frio"]))
        dq = max(d_min_q, float(cand["diametro_tubo_quente"]))

        if self.respeitar_teto_diametro_config:
            df = min(float(self.variaveis_config["diametro_tubo_frio"]["max"]), df)
            dq = min(float(self.variaveis_config["diametro_tubo_quente"]["max"]), dq)

        par_valido = self._validar_par_diametros(cand, df, dq, matriz_secoes)

        # Caso 1: par atual excede a geometria -> encolhe preservando a razao df/dq
        if not par_valido:
            if not self._validar_par_diametros(cand, d_min_f, d_min_q, matriz_secoes):
                return False

            lo = 0.0
            hi = 1.0
            melhor_f = d_min_f
            melhor_q = d_min_q
            for _ in range(24):
                mid = 0.5 * (lo + hi)
                tf = round(max(d_min_f, mid * df), 6)
                tq = round(max(d_min_q, mid * dq), 6)
                if self._validar_par_diametros(cand, tf, tq, matriz_secoes):
                    lo = mid
                    melhor_f = tf
                    melhor_q = tq
                else:
                    hi = mid

            cand["diametro_tubo_frio"] = melhor_f
            cand["diametro_tubo_quente"] = melhor_q
            return True

        # Caso 2: par atual valido e expansao ativa -> cresce preservando a razao df/dq
        if permitir_expansao:
            gap_min = float(CONSTANTES["GAP_MINIMO"])
            d_teto_geom = min(float(cand["largura"]), float(cand["altura"])) - 2.0 * gap_min
            if self.respeitar_teto_diametro_config:
                teto_f = min(
                    float(self.variaveis_config["diametro_tubo_frio"]["max"]),
                    d_teto_geom,
                )
                teto_q = min(
                    float(self.variaveis_config["diametro_tubo_quente"]["max"]),
                    d_teto_geom,
                )
            else:
                teto_f = d_teto_geom
                teto_q = d_teto_geom

            k_hi = min(teto_f / max(df, 1e-9), teto_q / max(dq, 1e-9))
            if k_hi > 1.0 + 1e-6:
                tf_hi = round(k_hi * df, 6)
                tq_hi = round(k_hi * dq, 6)
                if self._validar_par_diametros(cand, tf_hi, tq_hi, matriz_secoes):
                    cand["diametro_tubo_frio"] = tf_hi
                    cand["diametro_tubo_quente"] = tq_hi
                    return True

                lo = 1.0
                hi = k_hi
                melhor_f = round(df, 6)
                melhor_q = round(dq, 6)
                for _ in range(24):
                    mid = 0.5 * (lo + hi)
                    tf = round(mid * df, 6)
                    tq = round(mid * dq, 6)
                    if self._validar_par_diametros(cand, tf, tq, matriz_secoes):
                        lo = mid
                        melhor_f = tf
                        melhor_q = tq
                    else:
                        hi = mid

                cand["diametro_tubo_frio"] = melhor_f
                cand["diametro_tubo_quente"] = melhor_q
                return True

        cand["diametro_tubo_frio"] = round(df, 6)
        cand["diametro_tubo_quente"] = round(dq, 6)
        return True

    def _reparar_candidato(self, candidato):
        reparado = self._normalizar_candidato(candidato, aplicar_reducao=True)

        if reparado["furos_na_linha"] * reparado["furos_na_coluna"] < 2:
            if self.variaveis_config["furos_na_coluna"]["max"] >= 2:
                reparado["furos_na_coluna"] = 2
            elif self.variaveis_config["furos_na_linha"]["max"] >= 2:
                reparado["furos_na_linha"] = 2
            reparado = self._normalizar_candidato(reparado, aplicar_reducao=True)

        permitir_expansao = (
            self.espaco_reduzido_ativo
            and self.diametros_independentes
            and self.expandir_diametros_ate_limite
        )

        # Passo 1: ajustar/expandir diametros preservando a razao df/dq
        if self.diametros_independentes:
            if self._ajustar_diametros_proporcionalmente(
                reparado, permitir_expansao=permitir_expansao
            ):
                reparado = self._normalizar_candidato(reparado, aplicar_reducao=True)
                valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
                if valido:
                    return reparado
        else:
            valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
            if valido:
                return reparado

        gap_min = float(CONSTANTES["GAP_MINIMO"])
        margem_seguranca = max(1e-4, self.tol_restricoes)

        # Passo 2: expandir largura e altura (somente se nao estiverem fixas)
        if not (self.espaco_reduzido_ativo and self.fixar_dimensoes_no_maximo):
            nx = reparado["furos_na_linha"]
            ny = reparado["furos_na_coluna"]
            d_max_atual = max(
                reparado["diametro_tubo_frio"], reparado["diametro_tubo_quente"]
            )
            largura_min_nec = nx * d_max_atual + gap_min * (nx + 1) + margem_seguranca
            altura_min_nec = ny * d_max_atual + gap_min * (ny + 1) + margem_seguranca

            reparado["largura"] = round(
                min(
                    float(self.variaveis_config["largura"]["max"]),
                    max(reparado["largura"], largura_min_nec),
                ),
                6,
            )
            reparado["altura"] = round(
                min(
                    float(self.variaveis_config["altura"]["max"]),
                    max(reparado["altura"], altura_min_nec),
                ),
                6,
            )
            if self.diametros_independentes:
                self._ajustar_diametros_proporcionalmente(
                    reparado, permitir_expansao=permitir_expansao
                )
            reparado = self._normalizar_candidato(reparado, aplicar_reducao=True)
            valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
            if valido:
                return reparado

        # Passo 3: reduzir quantidade de tubos preservando nx * ny >= 2
        min_nx = int(self.variaveis_config["furos_na_linha"]["min"])
        min_ny = int(self.variaveis_config["furos_na_coluna"]["min"])
        while reparado["furos_na_linha"] * reparado["furos_na_coluna"] > 2:
            nx = reparado["furos_na_linha"]
            ny = reparado["furos_na_coluna"]
            d_min_req = max(
                float(self.variaveis_config["diametro_tubo_frio"]["min"]),
                float(self.variaveis_config["diametro_tubo_quente"]["min"]),
            )
            falha_x = (
                nx * d_min_req + gap_min * (nx + 1) + margem_seguranca
                > reparado["largura"]
            )
            falha_y = (
                ny * d_min_req + gap_min * (ny + 1) + margem_seguranca
                > reparado["altura"]
            )

            reduziu = False
            if falha_x and nx > min_nx and (nx - 1) * ny >= 2:
                reparado["furos_na_linha"] = nx - 1
                reduziu = True
            if falha_y and ny > min_ny and reparado["furos_na_linha"] * (ny - 1) >= 2:
                reparado["furos_na_coluna"] = ny - 1
                reduziu = True
            if not reduziu:
                if ny >= nx and ny > min_ny and nx * (ny - 1) >= 2:
                    reparado["furos_na_coluna"] = ny - 1
                elif nx > min_nx and (nx - 1) * ny >= 2:
                    reparado["furos_na_linha"] = nx - 1
                else:
                    break

            reparado = self._normalizar_candidato(reparado, aplicar_reducao=True)
            if self.diametros_independentes:
                self._ajustar_diametros_proporcionalmente(
                    reparado, permitir_expansao=permitir_expansao
                )
            valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
            if valido:
                return reparado

        return self._normalizar_candidato(reparado, aplicar_reducao=True)

    def _calcular_objetivo(self, resultados, comprimento):
        q_medio = resultados.get("Q_medio")
        q_quente = resultados.get("Q_quente")
        q_frio = resultados.get("Q_frio")

        if (
            not _eh_numero_finito(q_medio)
            or not _eh_numero_finito(q_quente)
            or not _eh_numero_finito(q_frio)
            or not _eh_numero_finito(comprimento)
        ):
            return None, "Metricas termicas ou comprimento invalidos (NaN/None)."

        if comprimento <= 0.0:
            return None, "Comprimento nao positivo (Z={:.4g}).".format(comprimento)

        if q_medio <= 0.0 or q_quente <= 0.0 or q_frio <= 0.0:
            return (
                None,
                "Taxa de transferencia de calor nao positiva (Q_medio={:.4g}).".format(
                    q_medio
                ),
            )

        q_por_comprimento = float(q_medio) / float(comprimento)
        return q_por_comprimento, ""

    def _avaliar(
        self,
        candidato,
        iteracao,
        fase,
        nome_job_custom=None,
        manter_odb=False,
        ignorar_cache=False,
        aplicar_reducao=True,
    ):
        candidato = self._normalizar_candidato(
            candidato, aplicar_reducao=aplicar_reducao
        )
        chave = self._chave_candidato(candidato)

        if not ignorar_cache and chave in self._cache_avaliacoes:
            return self._cache_avaliacoes[chave]

        if not ignorar_cache and self._total_avaliacoes >= self.max_avaliacoes:
            return None

        valido, erro_validacao, matriz_secoes = self._validar_candidato(
            candidato, aplicar_reducao=aplicar_reducao
        )
        if not valido:
            registro_inv = {
                "avaliacao": self._total_avaliacoes,
                "iteracao": iteracao,
                "fase": fase,
                "viavel": False,
                "valor_objetivo": None,
                "observacao": erro_validacao,
                "parametros": dict(candidato),
            }
            if not ignorar_cache:
                self._cache_avaliacoes[chave] = registro_inv
            return registro_inv

        if not ignorar_cache:
            self._total_avaliacoes += 1
        num_eval = self._total_avaliacoes
        sufixo = "{:03d}".format(num_eval)
        nome_modelo = (
            "ModOpt_{}".format(nome_job_custom)
            if nome_job_custom
            else "ModOpt_{}".format(sufixo)
        )
        nome_peca = (
            "PecaOpt_{}".format(nome_job_custom)
            if nome_job_custom
            else "PecaOpt_{}".format(sufixo)
        )
        nome_job = nome_job_custom or "JobOpt_{}".format(sufixo)

        rotulo_eval = (
            "Final ODB"
            if ignorar_cache
            else "Eval {}/{}".format(num_eval, self.max_avaliacoes)
        )
        print(
            "\n[Otimizacao | {} | Iter {} | {}] "
            "L={:.3f}, H={:.3f}, Z={:.3f}, grade={}x{}, df={:.4f}, dq={:.4f}".format(
                rotulo_eval,
                iteracao,
                fase,
                candidato["largura"],
                candidato["altura"],
                candidato["comprimento"],
                candidato["furos_na_linha"],
                candidato["furos_na_coluna"],
                candidato["diametro_tubo_frio"],
                candidato["diametro_tubo_quente"],
            )
        )

        registro = {
            "avaliacao": num_eval,
            "iteracao": iteracao,
            "fase": fase,
            "total_tubos": candidato["furos_na_linha"] * candidato["furos_na_coluna"],
            "viavel": False,
            "valor_objetivo": None,
            "melhor_objetivo_ate_agora": (
                self.melhor_registro["valor_objetivo"]
                if self.melhor_registro is not None
                else None
            ),
            "Q_por_comprimento": None,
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
            "num_elementos_total": None,
            "tempo_execucao_s": 0.0,
            "observacao": "",
            "parametros": dict(candidato),
            "nome_job": nome_job,
        }
        for nome in NOMES_VARIAVEIS:
            registro[nome] = candidato[nome]

        inicio = time.time()
        try:
            executor = self._obter_executor()
            simulacao = executor(
                largura=candidato["largura"],
                altura=candidato["altura"],
                comprimento=candidato["comprimento"],
                furos_na_linha=candidato["furos_na_linha"],
                furos_na_coluna=candidato["furos_na_coluna"],
                diametro_tubo_frio=candidato["diametro_tubo_frio"],
                diametro_tubo_quente=candidato["diametro_tubo_quente"],
                matriz_secoes=matriz_secoes,
                nome_modelo=nome_modelo,
                nome_peca=nome_peca,
                nome_job=nome_job,
                retornar_simulacao=True,
                abrir_visualizacao=False,
                limpar_mdb=True,
                limpar_arquivos_job=True,
                manter_odb=manter_odb,
            )
            duracao = time.time() - inicio
            if simulacao is None or simulacao.resultados is None:
                raise RuntimeError("Simulacao finalizada sem resultados.")

            res = simulacao.resultados
            registro["tempo_execucao_s"] = round(float(duracao), 3)
            registro["Q_medio"] = res.get("Q_medio")
            registro["Q_quente"] = res.get("Q_quente")
            registro["Q_frio"] = res.get("Q_frio")
            registro["T_media_quente"] = res.get("T_media_quente")
            registro["T_media_frio"] = res.get("T_media_frio")
            registro["massa_solido"] = res.get("massa_solido")
            registro["volume_solido"] = res.get("volume_solido")
            registro["volume_total"] = res.get("volume_total")
            registro["fracao_solido"] = res.get("fracao_solido")
            registro["erro_balanco_energia"] = res.get("erro_balanco_energia")
            registro["num_elementos_total"] = res.get("num_elementos_total")

            if (
                _eh_numero_finito(registro["Q_medio"])
                and _eh_numero_finito(candidato["comprimento"])
                and candidato["comprimento"] > 0.0
            ):
                registro["Q_por_comprimento"] = float(registro["Q_medio"]) / float(
                    candidato["comprimento"]
                )
            if (
                _eh_numero_finito(registro["Q_medio"])
                and _eh_numero_finito(registro["massa_solido"])
                and registro["massa_solido"] > 0.0
            ):
                registro["Q_por_massa"] = float(registro["Q_medio"]) / float(
                    registro["massa_solido"]
                )
            if (
                _eh_numero_finito(registro["Q_medio"])
                and _eh_numero_finito(registro["volume_total"])
                and registro["volume_total"] > 0.0
            ):
                registro["Q_por_volume"] = float(registro["Q_medio"]) / float(
                    registro["volume_total"]
                )

            valor_obj, erro_obj = self._calcular_objetivo(
                res, candidato["comprimento"]
            )
            if valor_obj is None:
                registro["viavel"] = False
                registro["observacao"] = erro_obj
                print("  -> INVIAVEL ({:.1f}s): {}".format(duracao, erro_obj))
            else:
                if self.q_por_comprimento_referencia is None:
                    self.q_por_comprimento_referencia = float(valor_obj)
                    self.q_referencia = float(registro["Q_medio"])

                registro["viavel"] = True
                registro["valor_objetivo"] = valor_obj
                if (
                    self.melhor_registro is None
                    or valor_obj > self.melhor_registro["valor_objetivo"]
                ):
                    self.melhor_registro = dict(registro)
                registro["melhor_objetivo_ate_agora"] = self.melhor_registro[
                    "valor_objetivo"
                ]
                print(
                    "  -> OK ({:.1f}s) | Q/Z={:.2f} W/m (melhor={:.2f} W/m) | "
                    "Q={:.2f} W | df={:.4f}, dq={:.4f}".format(
                        duracao,
                        valor_obj,
                        self.melhor_registro["valor_objetivo"],
                        registro["Q_medio"],
                        candidato["diametro_tubo_frio"],
                        candidato["diametro_tubo_quente"],
                    )
                )
        except Exception as erro:
            duracao = time.time() - inicio
            registro["tempo_execucao_s"] = round(float(duracao), 3)
            registro["viavel"] = False
            registro["observacao"] = str(erro)
            print("  -> ERRO ({:.1f}s): {}".format(duracao, erro))

        if not ignorar_cache:
            self._cache_avaliacoes[chave] = registro
            self.historico.append(registro)
            self._salvar_historico_csv()

        return registro

    def _gerar_amostras_lhs(self, quantidade):
        if quantidade <= 0:
            return []

        base = self._normalizar_candidato(
            self.parametros_iniciais, aplicar_reducao=True
        )
        colunas = {}
        for nome in self.variaveis_ativas:
            limites = self.variaveis_config[nome]
            val_min = float(limites["min"])
            val_max = float(limites["max"])
            estratos = [
                (i + self.rng.random()) / float(quantidade) for i in range(quantidade)
            ]
            self.rng.shuffle(estratos)
            if self._eh_inteira(nome):
                colunas[nome] = [
                    min(
                        int(val_max),
                        int(math.floor(val_min + u * (val_max - val_min + 1.0))),
                    )
                    for u in estratos
                ]
            else:
                colunas[nome] = [val_min + u * (val_max - val_min) for u in estratos]

        amostras = []
        chaves_vistas = set([self._chave_candidato(self.parametros_iniciais)])
        for indice in range(quantidade):
            candidato = dict(base)
            for nome in self.variaveis_ativas:
                candidato[nome] = colunas[nome][indice]
            reparado = self._reparar_candidato(candidato)
            valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
            chave = self._chave_candidato(reparado)
            if valido and chave not in chaves_vistas:
                chaves_vistas.add(chave)
                amostras.append(reparado)

        tentativas_extra = 0
        max_tentativas_extra = quantidade * 6
        while len(amostras) < quantidade and tentativas_extra < max_tentativas_extra:
            tentativas_extra += 1
            candidato = dict(base)
            for nome in self.variaveis_ativas:
                limites = self.variaveis_config[nome]
                val_min = float(limites["min"])
                val_max = float(limites["max"])
                if self._eh_inteira(nome):
                    candidato[nome] = self.rng.randint(int(val_min), int(val_max))
                else:
                    candidato[nome] = val_min + self.rng.random() * (val_max - val_min)
            reparado = self._reparar_candidato(candidato)
            valido, _, _ = self._validar_candidato(reparado, aplicar_reducao=True)
            chave = self._chave_candidato(reparado)
            if valido and chave not in chaves_vistas:
                chaves_vistas.add(chave)
                amostras.append(reparado)

        return amostras

    def _passo_relativo_maximo(self, passos_continuos):
        max_rel = 0.0
        for nome, passo in passos_continuos.items():
            limites = self.variaveis_config[nome]
            amplitude = float(limites["max"]) - float(limites["min"])
            if amplitude > 0.0:
                max_rel = max(max_rel, float(passo) / amplitude)
        return max_rel

    def _eh_melhor(self, registro_novo, registro_atual):
        if registro_novo is None or not registro_novo.get("viavel"):
            return False
        if registro_atual is None or not registro_atual.get("viavel"):
            return True
        return registro_novo["valor_objetivo"] > (
            registro_atual["valor_objetivo"] + 1e-12
        )

    def _salvar_historico_csv(self):
        _garantir_diretorio(self.diretorio_saida)
        arquivo = _abrir_csv_escrita(self.caminho_historico_csv)
        try:
            escritor = csv.writer(arquivo)
            escritor.writerow(COLUNAS_HISTORICO_CSV)
            for reg in self.historico:
                escritor.writerow([reg.get(col, "") for col in COLUNAS_HISTORICO_CSV])
        finally:
            arquivo.close()

    def _construir_comparacao(self, inicial, otimizado):
        metricas = (
            ("valor_objetivo", "Funcao objetivo Q/Z (W/m) [maior = melhor]"),
            ("Q_por_comprimento", "Transferencia de calor por metro Q/Z (W/m)"),
            ("Q_medio", "Taxa media de calor Q_medio (W)"),
            ("Q_quente", "Taxa de calor tubos quentes Q_quente (W)"),
            ("Q_frio", "Taxa de calor tubos frios Q_frio (W)"),
            ("T_media_quente", "Temperatura media saida quente"),
            ("T_media_frio", "Temperatura media saida frio"),
            ("massa_solido", "Massa do solido (kg) [monitorada]"),
            ("volume_solido", "Volume do solido (m3)"),
            ("fracao_solido", "Fracao volumetrica de solido"),
            ("Q_por_massa", "Calor especifico por massa Q/m (W/kg)"),
            ("Q_por_volume", "Densidade de potencia Q/V (W/m3)"),
            ("erro_balanco_energia", "Erro relativo do balanco de energia"),
            ("largura", "Largura do bloco (X)"),
            ("altura", "Altura do bloco (Y)"),
            ("comprimento", "Comprimento do bloco (Z)"),
            ("furos_na_linha", "Tubos na linha (X)"),
            ("furos_na_coluna", "Tubos na coluna (Y)"),
            ("total_tubos", "Total de tubos"),
            ("diametro_tubo_frio", "Diametro tubo frio"),
            ("diametro_tubo_quente", "Diametro tubo quente"),
            ("num_elementos_total", "Numero total de elementos da malha"),
        )

        linhas = []
        for chave, rotulo in metricas:
            val_ini = inicial.get(chave)
            val_opt = otimizado.get(chave)
            delta_abs = None
            delta_pct = None
            if _eh_numero_finito(val_ini) and _eh_numero_finito(val_opt):
                delta_abs = float(val_opt) - float(val_ini)
                if abs(float(val_ini)) > 1e-12:
                    delta_pct = 100.0 * delta_abs / abs(float(val_ini))

            linhas.append(
                {
                    "chave": chave,
                    "metrica": rotulo,
                    "inicial": val_ini,
                    "otimizado": val_opt,
                    "variacao_absoluta": delta_abs,
                    "variacao_percentual": delta_pct,
                }
            )
        return linhas

    def _salvar_comparacao_csv(self, comparacao):
        _garantir_diretorio(self.diretorio_saida)
        arquivo = _abrir_csv_escrita(self.caminho_comparacao_csv)
        try:
            escritor = csv.writer(arquivo)
            escritor.writerow(
                (
                    "chave",
                    "metrica",
                    "inicial",
                    "otimizado",
                    "variacao_absoluta",
                    "variacao_percentual",
                )
            )
            for item in comparacao:
                escritor.writerow(
                    (
                        item["chave"],
                        item["metrica"],
                        item["inicial"],
                        item["otimizado"],
                        item["variacao_absoluta"],
                        item["variacao_percentual"],
                    )
                )
        finally:
            arquivo.close()

    def _gerar_graficos(self, comparacao):
        arquivos_gerados = []
        if not self.gerar_graficos:
            return arquivos_gerados

        try:
            import matplotlib

            try:
                matplotlib.use("Agg")
            except Exception:
                pass
            import matplotlib.pyplot as plt
        except Exception as erro:
            print(
                "\nAviso: matplotlib indisponivel neste ambiente ({}). "
                "Os resultados foram salvos em CSV/JSON para plotagem externa.".format(
                    erro
                )
            )
            return arquivos_gerados

        _garantir_diretorio(self.diretorio_saida)
        viaveis = [r for r in self.historico if r.get("viavel")]
        if not viaveis:
            return arquivos_gerados

        try:
            evals = [r["avaliacao"] for r in viaveis]
            objs = [r["valor_objetivo"] for r in viaveis]
            melhor_obj = [r["melhor_objetivo_ate_agora"] for r in viaveis]

            fig, ax = plt.subplots(figsize=(9, 4.8))
            ax.scatter(
                evals,
                objs,
                color="#6baed6",
                s=28,
                alpha=0.8,
                label="Avaliacoes viaveis",
            )
            ax.step(
                evals,
                melhor_obj,
                where="post",
                color="#08519c",
                linewidth=2.2,
                label="Melhor Q/Z ate a avaliacao",
            )
            ax.axhline(
                self.registro_inicial["valor_objetivo"],
                color="#636363",
                linestyle="--",
                linewidth=1.0,
                label="Modelo inicial ({:.2f} W/m)".format(
                    self.registro_inicial["valor_objetivo"]
                ),
            )
            ax.set_xlabel("Numero da avaliacao")
            ax.set_ylabel("Transferencia de calor por metro Q/Z (W/m)")
            ax.set_title("Convergencia da Otimizacao (Maximizar Q/Z)")
            ax.grid(True, linestyle="--", alpha=0.4)
            ax.legend(loc="best")
            fig.tight_layout()
            caminho_conv = os.path.join(
                self.diretorio_saida, "otimizacao_convergencia.png"
            )
            fig.savefig(caminho_conv, dpi=150)
            plt.close(fig)
            arquivos_gerados.append(caminho_conv)

            qs = [r["Q_medio"] for r in viaveis]
            comprimentos = [r["comprimento"] for r in viaveis]

            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8))
            ax1.plot(
                evals,
                objs,
                marker="o",
                markersize=4,
                color="#1f77b4",
                label="Q/Z (W/m)",
            )
            ax1.set_xlabel("Numero da avaliacao")
            ax1.set_ylabel("Taxa de calor por metro Q/Z (W/m)", color="#1f77b4")
            ax1.tick_params(axis="y", labelcolor="#1f77b4")
            ax1.grid(True, linestyle="--", alpha=0.4)

            ax1_dir = ax1.twinx()
            ax1_dir.plot(
                evals,
                qs,
                marker="s",
                markersize=4,
                linestyle="--",
                color="#d62728",
                label="Q_medio (W)",
            )
            ax1_dir.set_ylabel("Taxa de calor total Q_medio (W)", color="#d62728")
            ax1_dir.tick_params(axis="y", labelcolor="#d62728")
            ax1.set_title("Evolucao de Q/Z (W/m) e Q_medio (W)")

            scatter = ax2.scatter(
                comprimentos, objs, c=evals, cmap="viridis", s=38, alpha=0.85
            )
            ax2.scatter(
                [self.registro_inicial["comprimento"]],
                [self.registro_inicial["valor_objetivo"]],
                color="#d62728",
                marker="X",
                s=110,
                zorder=5,
                label="Modelo inicial",
            )
            ax2.scatter(
                [self.melhor_registro["comprimento"]],
                [self.melhor_registro["valor_objetivo"]],
                color="#2ca02c",
                marker="*",
                s=150,
                zorder=6,
                label="Modelo otimizado",
            )
            ax2.set_xlabel("Comprimento do bloco Z (m)")
            ax2.set_ylabel("Taxa de calor por metro Q/Z (W/m) [maximizar]")
            ax2.set_title("Desempenho Termico por Metro vs Comprimento")
            ax2.grid(True, linestyle="--", alpha=0.4)
            ax2.legend(loc="best")
            fig.colorbar(scatter, ax=ax2, label="Avaliacao")
            fig.tight_layout()
            caminho_obj = os.path.join(self.diretorio_saida, "otimizacao_objetivos.png")
            fig.savefig(caminho_obj, dpi=150)
            plt.close(fig)
            arquivos_gerados.append(caminho_obj)

            chaves_barra = (
                ("Q_por_comprimento", "Q / Z (W/m)"),
                ("Q_medio", "Q_medio (W)"),
                ("Q_por_massa", "Q / Massa"),
                ("Q_por_volume", "Q / Volume"),
            )
            rotulos = []
            valores_norm_ini = []
            valores_norm_opt = []
            mapa_comp = dict((item["chave"], item) for item in comparacao)
            for chave, rotulo in chaves_barra:
                item = mapa_comp.get(chave)
                if (
                    item
                    and _eh_numero_finito(item["inicial"])
                    and _eh_numero_finito(item["otimizado"])
                    and abs(item["inicial"]) > 1e-12
                ):
                    rotulos.append(rotulo)
                    valores_norm_ini.append(1.0)
                    valores_norm_opt.append(
                        float(item["otimizado"]) / float(item["inicial"])
                    )

            if rotulos:
                posicoes = list(range(len(rotulos)))
                largura_barra = 0.35
                fig, ax = plt.subplots(figsize=(8.5, 4.5))
                ax.bar(
                    [p - largura_barra / 2.0 for p in posicoes],
                    valores_norm_ini,
                    width=largura_barra,
                    color="#9ecae1",
                    label="Modelo inicial (= 1.0)",
                )
                ax.bar(
                    [p + largura_barra / 2.0 for p in posicoes],
                    valores_norm_opt,
                    width=largura_barra,
                    color="#08519c",
                    label="Modelo otimizado (relativo)",
                )
                ax.axhline(1.0, color="#636363", linestyle="--", linewidth=0.9)
                ax.set_xticks(posicoes)
                ax.set_xticklabels(rotulos)
                ax.set_ylabel("Razao Otimizado / Inicial")
                ax.set_title("Comparacao Relativa: Modelo Inicial vs Otimizado")
                ax.grid(True, axis="y", linestyle="--", alpha=0.4)
                ax.legend(loc="best")
                fig.tight_layout()
                caminho_comp = os.path.join(
                    self.diretorio_saida, "otimizacao_comparacao.png"
                )
                fig.savefig(caminho_comp, dpi=150)
                plt.close(fig)
                arquivos_gerados.append(caminho_comp)
        except Exception as erro:
            print(
                "\nAviso: erro ao gerar graficos ({}). "
                "CSV e JSON continuarao sendo salvos normalmente.".format(erro)
            )

        return arquivos_gerados

    def _imprimir_comparacao(self, comparacao, motivo_parada, tempo_total):
        print("\n" + "=" * 86)
        print("RESULTADO DA OTIMIZACAO: MODELO INICIAL VS MODELO OTIMIZADO")
        print("=" * 86)
        print("Motivo de parada: {}".format(motivo_parada))
        print(
            "Avaliacoes realizadas: {}/{} | Objetivo: maximizar Q/Z ({}) | "
            "Tempo total: {:.1f}s".format(
                self._total_avaliacoes,
                self.max_avaliacoes,
                self.unidade_objetivo,
                tempo_total,
            )
        )
        print(
            "\n{:<38} {:>12} {:>12} {:>11} {:>9}".format(
                "Metrica", "Inicial", "Otimizado", "Delta", "Var (%)"
            )
        )
        print("-" * 86)
        for item in comparacao:
            ini = item["inicial"]
            opt = item["otimizado"]
            d_abs = item["variacao_absoluta"]
            d_pct = item["variacao_percentual"]
            ini_str = "{:.4g}".format(ini) if _eh_numero_finito(ini) else "-"
            opt_str = "{:.4g}".format(opt) if _eh_numero_finito(opt) else "-"
            abs_str = "{:+.4g}".format(d_abs) if _eh_numero_finito(d_abs) else "-"
            pct_str = "{:+.2f}%".format(d_pct) if _eh_numero_finito(d_pct) else "-"
            print(
                "{:<38} {:>12} {:>12} {:>11} {:>9}".format(
                    item["metrica"][:38], ini_str, opt_str, abs_str, pct_str
                )
            )

        print("\nArquivos salvos:")
        print(
            "  - Historico CSV:  {}".format(os.path.abspath(self.caminho_historico_csv))
        )
        print(
            "  - Comparacao CSV: {}".format(
                os.path.abspath(self.caminho_comparacao_csv)
            )
        )
        print(
            "  - Resumo JSON:    {}".format(os.path.abspath(self.caminho_resumo_json))
        )
        print("=" * 86)

    def executar(self):
        inicio_total = time.time()
        _garantir_diretorio(self.diretorio_saida)

        print("\n" + "=" * 86)
        print("INICIANDO OTIMIZACAO DO TROCADOR DE CALOR")
        print("=" * 86)
        print(
            "Formulacao: maximizar f(x) = Q_medio / comprimento ({})".format(
                self.unidade_objetivo
            )
        )
        print(
            "Variaveis ativas ({}): {}".format(
                len(self.variaveis_ativas), ", ".join(self.variaveis_ativas)
            )
        )
        if self.espaco_reduzido_ativo:
            print(
                "Espaco reduzido ATIVO: dimensoes_no_maximo={} | "
                "diametros_independentes={} | expandir_ate_limite={} | "
                "teto_diametro_config={}".format(
                    self.fixar_dimensoes_no_maximo,
                    self.diametros_independentes,
                    self.expandir_diametros_ate_limite,
                    self.respeitar_teto_diametro_config,
                )
            )
        print(
            "Limites: max_iteracoes={} | max_avaliacoes={} | semente={}".format(
                self.max_iteracoes, self.max_avaliacoes, self.semente_aleatoria
            )
        )

        # Fase 0: Avaliacao do modelo inicial (sem reducao, para referencia)
        self.registro_inicial = self._avaliar(
            self.parametros_iniciais,
            iteracao=0,
            fase="inicial",
            nome_job_custom="JobOpt_Inicial",
            manter_odb=self.manter_odb_finais,
            aplicar_reducao=False,
        )
        if self.registro_inicial is None or not self.registro_inicial.get("viavel"):
            raise RuntimeError(
                "A avaliacao do modelo inicial falhou: {}".format(
                    self.registro_inicial.get("observacao")
                    if self.registro_inicial
                    else "erro desconhecido"
                )
            )

        algoritmo_usado = (
            "Hibrido LHS Viavel + Pattern Search (Hooke-Jeeves) Misto-Inteiro "
            "com Diametros Independentes"
        )
        motivo_parada = "Limite maximo de iteracoes atingido."
        convergiu = False

        # Fase 1: Exploracao global via Latin Hypercube Sampling viavel
        restante_apos_inicial = self.max_avaliacoes - self._total_avaliacoes
        n_exploracao = min(
            16,
            max(6, int(round(0.15 * self.max_avaliacoes))),
            max(0, restante_apos_inicial),
        )
        amostras_lhs = self._gerar_amostras_lhs(n_exploracao)
        if amostras_lhs:
            print(
                "\n--- Fase 1: Exploracao global ({} amostras LHS viaveis) ---".format(
                    len(amostras_lhs)
                )
            )
            for amostra in amostras_lhs:
                if self._total_avaliacoes >= self.max_avaliacoes:
                    break
                self._avaliar(
                    amostra,
                    iteracao=0,
                    fase="exploracao_lhs",
                    aplicar_reducao=True,
                )

        # Fase 2: Refinamento local via Pattern Search / Hooke-Jeeves misto-inteiro
        print("\n--- Fase 2: Refinamento local (Pattern Search misto-inteiro) ---")
        viaveis_busca = [
            r
            for r in self.historico
            if r.get("viavel") and r.get("fase") != "inicial"
        ]
        if self.espaco_reduzido_ativo and viaveis_busca:
            registro_atual = dict(
                max(viaveis_busca, key=lambda r: r["valor_objetivo"])
            )
            ponto_atual = dict(registro_atual["parametros"])
        else:
            ponto_atual = self._reparar_candidato(self.melhor_registro["parametros"])
            registro_atual = dict(self.melhor_registro)

        passos_continuos = {}
        for nome in self.variaveis_ativas:
            if not self._eh_inteira(nome):
                limites = self.variaveis_config[nome]
                passos_continuos[nome] = 0.20 * (
                    float(limites["max"]) - float(limites["min"])
                )

        iteracoes_estagnadas = 0
        tem_ambos_diametros = (
            "diametro_tubo_frio" in self.variaveis_ativas
            and "diametro_tubo_quente" in self.variaveis_ativas
        )

        for iteracao in range(1, self.max_iteracoes + 1):
            if self._total_avaliacoes >= self.max_avaliacoes:
                motivo_parada = "Limite maximo de avaliacoes atingido."
                break

            ponto_base_iter = dict(ponto_atual)
            registro_base_iter = dict(registro_atual)
            houve_melhoria = False

            # Busca por coordenada individual
            for nome in self.variaveis_ativas:
                if self._total_avaliacoes >= self.max_avaliacoes:
                    break

                passo = 1 if self._eh_inteira(nome) else passos_continuos[nome]
                for direcao in (1.0, -1.0):
                    if self._total_avaliacoes >= self.max_avaliacoes:
                        break

                    tentativa = dict(ponto_atual)
                    tentativa[nome] = tentativa[nome] + direcao * passo
                    tentativa = self._reparar_candidato(tentativa)

                    if self._chave_candidato(tentativa) == self._chave_candidato(
                        ponto_atual
                    ):
                        continue

                    reg_tentativa = self._avaliar(
                        tentativa,
                        iteracao=iteracao,
                        fase="busca_exploratoria",
                        aplicar_reducao=True,
                    )
                    if self._eh_melhor(reg_tentativa, registro_atual):
                        ponto_atual = dict(reg_tentativa["parametros"])
                        registro_atual = dict(reg_tentativa)
                        houve_melhoria = True
                        break

            # Busca acoplada na fronteira de diametros (+df/-dq e -df/+dq)
            if tem_ambos_diametros and self._total_avaliacoes < self.max_avaliacoes:
                passo_f = passos_continuos["diametro_tubo_frio"]
                passo_q = passos_continuos["diametro_tubo_quente"]
                for sinal_f, sinal_q in ((1.0, -1.0), (-1.0, 1.0)):
                    if self._total_avaliacoes >= self.max_avaliacoes:
                        break
                    tentativa = dict(ponto_atual)
                    tentativa["diametro_tubo_frio"] += sinal_f * passo_f
                    tentativa["diametro_tubo_quente"] += sinal_q * passo_q
                    tentativa = self._reparar_candidato(tentativa)

                    if self._chave_candidato(tentativa) == self._chave_candidato(
                        ponto_atual
                    ):
                        continue

                    reg_acoplado = self._avaliar(
                        tentativa,
                        iteracao=iteracao,
                        fase="busca_acoplada_diametros",
                        aplicar_reducao=True,
                    )
                    if self._eh_melhor(reg_acoplado, registro_atual):
                        ponto_atual = dict(reg_acoplado["parametros"])
                        registro_atual = dict(reg_acoplado)
                        houve_melhoria = True
                        break

            # Passo de extrapolacao (Pattern Move de Hooke-Jeeves)
            if houve_melhoria and self._total_avaliacoes < self.max_avaliacoes:
                extrapolado = dict(ponto_atual)
                for nome in self.variaveis_ativas:
                    extrapolado[nome] = ponto_atual[nome] + (
                        ponto_atual[nome] - ponto_base_iter[nome]
                    )
                extrapolado = self._reparar_candidato(extrapolado)

                if self._chave_candidato(extrapolado) != self._chave_candidato(
                    ponto_atual
                ):
                    reg_ext = self._avaliar(
                        extrapolado,
                        iteracao=iteracao,
                        fase="passo_padrao",
                        aplicar_reducao=True,
                    )
                    if self._eh_melhor(reg_ext, registro_atual):
                        ponto_atual = dict(reg_ext["parametros"])
                        registro_atual = dict(reg_ext)

            if houve_melhoria:
                melhoria_abs = (
                    registro_atual["valor_objetivo"]
                    - registro_base_iter["valor_objetivo"]
                )
                base_obj = abs(registro_base_iter["valor_objetivo"])
                melhoria_rel = (
                    melhoria_abs / base_obj if base_obj > 1e-12 else melhoria_abs
                )
                passo_rel_max = self._passo_relativo_maximo(passos_continuos)

                if melhoria_rel <= self.tol_objetivo:
                    iteracoes_estagnadas += 1
                else:
                    iteracoes_estagnadas = 0

                if iteracoes_estagnadas >= 3:
                    if passo_rel_max <= self.tol_variaveis:
                        motivo_parada = (
                            "Convergencia atingida: melhoria relativa em Q/Z "
                            "({:.2e}) <= {:.2e}.".format(
                                melhoria_rel, self.tol_objetivo
                            )
                        )
                        convergiu = True
                        break
                    for nome in passos_continuos:
                        passos_continuos[nome] *= 0.5
                    iteracoes_estagnadas = 0
                    passo_rel_max = self._passo_relativo_maximo(passos_continuos)
                    print(
                        "  [Iter {}] Melhoria estagnada (dRel={:.2e}); reduzindo passos "
                        "continuos (passo relativo maximo = {:.5f}).".format(
                            iteracao, melhoria_rel, passo_rel_max
                        )
                    )
            else:
                iteracoes_estagnadas = 0
                for nome in passos_continuos:
                    passos_continuos[nome] *= 0.5
                passo_rel_max = self._passo_relativo_maximo(passos_continuos)
                if passos_continuos:
                    print(
                        "  [Iter {}] Sem melhoria; reduzindo passos continuos "
                        "(passo relativo maximo = {:.5f}).".format(
                            iteracao, passo_rel_max
                        )
                    )
                if passo_rel_max <= self.tol_variaveis:
                    motivo_parada = (
                        "Convergencia atingida: passo relativo ({:.2e}) <= {:.2e}.".format(
                            passo_rel_max, self.tol_variaveis
                        )
                    )
                    convergiu = True
                    break

        if not convergiu and self._total_avaliacoes >= self.max_avaliacoes:
            motivo_parada = "Limite maximo de avaliacoes ({}) atingido.".format(
                self.max_avaliacoes
            )

        # Preservar ODB do melhor modelo final, se diferente do inicial
        if self.manter_odb_finais and self._chave_candidato(
            self.melhor_registro["parametros"]
        ) != self._chave_candidato(self.registro_inicial["parametros"]):
            print("\n--- Gerando ODB preservado do modelo otimizado final ---")
            reg_final_odb = self._avaliar(
                self.melhor_registro["parametros"],
                iteracao=self.melhor_registro["iteracao"],
                fase="otimizado_final_odb",
                nome_job_custom="JobOpt_Final",
                manter_odb=True,
                ignorar_cache=True,
                aplicar_reducao=False,
            )
            if reg_final_odb is not None and reg_final_odb.get("viavel"):
                self.melhor_registro["nome_job"] = "JobOpt_Final"

        tempo_total = time.time() - inicio_total
        comparacao = self._construir_comparacao(
            self.registro_inicial, self.melhor_registro
        )
        self._salvar_comparacao_csv(comparacao)
        graficos = self._gerar_graficos(comparacao)

        resumo = {
            "data_execucao": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "formulacao": {
                "funcao_objetivo": "maximizar f(x) = Q_medio / comprimento (W/m)",
                "metrica": self.metrica_objetivo,
                "unidade": self.unidade_objetivo,
                "sentido": self.sentido_objetivo,
                "variaveis_ativas": list(self.variaveis_ativas),
                "espaco_reduzido": {
                    "ativo": self.espaco_reduzido_ativo,
                    "fixar_dimensoes_no_maximo": self.fixar_dimensoes_no_maximo,
                    "diametros_independentes": self.diametros_independentes,
                    "expandir_diametros_ate_limite": self.expandir_diametros_ate_limite,
                    "respeitar_teto_diametro_config": self.respeitar_teto_diametro_config,
                    "explorar_simetria_grade": self.explorar_simetria_grade,
                },
                "referencia_modelo_inicial": {
                    "Q_por_comprimento_0": self.q_por_comprimento_referencia,
                    "Q_0": self.q_referencia,
                },
                "tolerancias": {
                    "funcao_objetivo": self.tol_objetivo,
                    "variaveis": self.tol_variaveis,
                    "restricoes": self.tol_restricoes,
                },
            },
            "algoritmo": algoritmo_usado,
            "motivo_parada": motivo_parada,
            "total_avaliacoes": self._total_avaliacoes,
            "tempo_total_s": round(tempo_total, 3),
            "modelo_inicial": self.registro_inicial,
            "modelo_otimizado": self.melhor_registro,
            "comparacao": comparacao,
            "arquivos": {
                "historico_csv": os.path.abspath(self.caminho_historico_csv),
                "comparacao_csv": os.path.abspath(self.caminho_comparacao_csv),
                "resumo_json": os.path.abspath(self.caminho_resumo_json),
                "graficos": [os.path.abspath(g) for g in graficos],
            },
        }

        with open(self.caminho_resumo_json, "w") as arquivo_json:
            json.dump(resumo, arquivo_json, indent=2, sort_keys=True)

        self._imprimir_comparacao(comparacao, motivo_parada, tempo_total)
        resumo["historico"] = self.historico
        return resumo