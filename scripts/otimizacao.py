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

        objetivo_cfg = dict(self.configuracao.get("objetivo", {}))
        self.metrica_objetivo = objetivo_cfg.get("metrica", "Q_por_comprimento")
        self.unidade_objetivo = objetivo_cfg.get("unidade", "W/m")
        self.sentido_objetivo = objetivo_cfg.get("sentido", "maximizar")

        base_origem = (
            CONSTANTES["PARAMETROS_PADRAO"]
            if parametros_iniciais is None
            else parametros_iniciais
        )
        self.parametros_iniciais = self._normalizar_candidato(base_origem)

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

    def _normalizar_candidato(self, candidato):
        normalizado = {}
        for nome in NOMES_VARIAVEIS:
            limites = self.variaveis_config[nome]
            val_min = limites["min"]
            val_max = limites["max"]
            valor = float(candidato[nome])
            valor = max(float(val_min), min(float(val_max), valor))
            if self._eh_inteira(nome):
                normalizado[nome] = int(round(valor))
            else:
                normalizado[nome] = round(valor, 6)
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

    def _validar_candidato(self, candidato):
        for nome in NOMES_VARIAVEIS:
            limites = self.variaveis_config[nome]
            valor = candidato[nome]
            if (
                valor < limites["min"] - self.tol_restricoes
                or valor > limites["max"] + self.tol_restricoes
            ):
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

    def _reparar_candidato(self, candidato):
        reparado = self._normalizar_candidato(candidato)

        if reparado["furos_na_linha"] * reparado["furos_na_coluna"] < 2:
            if self.variaveis_config["furos_na_linha"]["max"] >= 2:
                reparado["furos_na_linha"] = 2
            elif self.variaveis_config["furos_na_coluna"]["max"] >= 2:
                reparado["furos_na_coluna"] = 2

        valido, _, _ = self._validar_candidato(reparado)
        if valido:
            return reparado

        gap_min = float(CONSTANTES["GAP_MINIMO"])
        margem_seguranca = max(1e-4, self.tol_restricoes)

        def _ajustar_diametros(cand):
            nx = cand["furos_na_linha"]
            ny = cand["furos_na_coluna"]
            d_max_x = (cand["largura"] - gap_min * (nx + 1)) / float(
                nx
            ) - margem_seguranca
            d_max_y = (cand["altura"] - gap_min * (ny + 1)) / float(
                ny
            ) - margem_seguranca
            d_max_permitido = min(d_max_x, d_max_y)
            for nome_d in ("diametro_tubo_frio", "diametro_tubo_quente"):
                d_min_var = float(self.variaveis_config[nome_d]["min"])
                d_alvo = max(d_min_var, d_max_permitido)
                if cand[nome_d] > d_alvo:
                    cand[nome_d] = round(d_alvo, 6)

        # Passo 1: tentar acomodar reduzindo os diametros ate o limite inferior
        _ajustar_diametros(reparado)
        reparado = self._normalizar_candidato(reparado)
        valido, _, _ = self._validar_candidato(reparado)
        if valido:
            return reparado

        # Passo 2: expandir largura e altura ate o maximo permitido e reajustar diametros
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
        _ajustar_diametros(reparado)
        reparado = self._normalizar_candidato(reparado)
        valido, _, _ = self._validar_candidato(reparado)
        if valido:
            return reparado

        # Passo 3: se ainda nao couber, reduzir a quantidade de tubos preservando nx * ny >= 2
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
                if nx >= ny and nx > min_nx and (nx - 1) * ny >= 2:
                    reparado["furos_na_linha"] = nx - 1
                elif ny > min_ny and nx * (ny - 1) >= 2:
                    reparado["furos_na_coluna"] = ny - 1
                else:
                    break

            _ajustar_diametros(reparado)
            reparado = self._normalizar_candidato(reparado)
            valido, _, _ = self._validar_candidato(reparado)
            if valido:
                return reparado

        return self._normalizar_candidato(reparado)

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
    ):
        candidato = self._normalizar_candidato(candidato)
        chave = self._chave_candidato(candidato)

        if not ignorar_cache and chave in self._cache_avaliacoes:
            return self._cache_avaliacoes[chave]

        if not ignorar_cache and self._total_avaliacoes >= self.max_avaliacoes:
            return None

        valido, erro_validacao, matriz_secoes = self._validar_candidato(candidato)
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
            "L={:.3f}, H={:.3f}, Z={:.3f}, grade={}x{}, df={:.3f}, dq={:.3f}".format(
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
                    "Q={:.2f} W | Z={:.3f} m".format(
                        duracao,
                        valor_obj,
                        self.melhor_registro["valor_objetivo"],
                        registro["Q_medio"],
                        candidato["comprimento"],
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

        colunas = {}
        for nome in NOMES_VARIAVEIS:
            limites = self.variaveis_config[nome]
            val_min = float(limites["min"])
            val_max = float(limites["max"])
            estratos = [
                (i + self.rng.random()) / float(quantidade) for i in range(quantidade)
            ]
            self.rng.shuffle(estratos)
            colunas[nome] = [val_min + u * (val_max - val_min) for u in estratos]

        amostras = []
        chaves_vistas = set([self._chave_candidato(self.parametros_iniciais)])
        for indice in range(quantidade):
            candidato = dict((nome, colunas[nome][indice]) for nome in NOMES_VARIAVEIS)
            reparado = self._reparar_candidato(candidato)
            valido, _, _ = self._validar_candidato(reparado)
            chave = self._chave_candidato(reparado)
            if valido and chave not in chaves_vistas:
                chaves_vistas.add(chave)
                amostras.append(reparado)

        tentativas_extra = 0
        max_tentativas_extra = quantidade * 5
        while len(amostras) < quantidade and tentativas_extra < max_tentativas_extra:
            tentativas_extra += 1
            candidato = {}
            for nome in NOMES_VARIAVEIS:
                limites = self.variaveis_config[nome]
                val_min = float(limites["min"])
                val_max = float(limites["max"])
                candidato[nome] = val_min + self.rng.random() * (val_max - val_min)
            reparado = self._reparar_candidato(candidato)
            valido, _, _ = self._validar_candidato(reparado)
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
            # 1. Convergencia da funcao objetivo (Q/Z em W/m)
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

            # 2. Evolucao Q/Z vs Q_medio e Q/Z vs Comprimento Z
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

            # 3. Comparacao normalizada Inicial vs Otimizado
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
            "Limites: max_iteracoes={} | max_avaliacoes={} | semente={}".format(
                self.max_iteracoes, self.max_avaliacoes, self.semente_aleatoria
            )
        )

        # Fase 0: Avaliacao do modelo inicial
        self.registro_inicial = self._avaliar(
            self.parametros_iniciais,
            iteracao=0,
            fase="inicial",
            nome_job_custom="JobOpt_Inicial",
            manter_odb=self.manter_odb_finais,
        )
        if self.registro_inicial is None or not self.registro_inicial.get("viavel"):
            raise RuntimeError(
                "A avaliacao do modelo inicial falhou: {}".format(
                    self.registro_inicial.get("observacao")
                    if self.registro_inicial
                    else "erro desconhecido"
                )
            )

        # Fase 1: Exploracao global via Latin Hypercube Sampling viavel
        restante_apos_inicial = self.max_avaliacoes - self._total_avaliacoes
        n_exploracao = min(
            14,
            max(4, int(round(0.15 * self.max_avaliacoes))),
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
                self._avaliar(amostra, iteracao=0, fase="exploracao_lhs")

        # Fase 2: Refinamento local via Pattern Search / Hooke-Jeeves misto-inteiro
        print("\n--- Fase 2: Refinamento local (Pattern Search misto-inteiro) ---")
        ponto_atual = dict(self.melhor_registro["parametros"])
        registro_atual = dict(self.melhor_registro)

        passos_continuos = {}
        for nome in NOMES_VARIAVEIS:
            if not self._eh_inteira(nome):
                limites = self.variaveis_config[nome]
                passos_continuos[nome] = 0.20 * (
                    float(limites["max"]) - float(limites["min"])
                )

        motivo_parada = "Limite maximo de iteracoes atingido."
        convergiu = False
        iteracoes_estagnadas = 0

        for iteracao in range(1, self.max_iteracoes + 1):
            if self._total_avaliacoes >= self.max_avaliacoes:
                motivo_parada = "Limite maximo de avaliacoes atingido."
                break

            ponto_base_iter = dict(ponto_atual)
            registro_base_iter = dict(registro_atual)
            houve_melhoria = False

            # Busca exploratoria coordenada a coordenada
            for nome in NOMES_VARIAVEIS:
                if self._total_avaliacoes >= self.max_avaliacoes:
                    break

                passo = 1 if self._eh_inteira(nome) else passos_continuos[nome]
                for direcao in (1.0, -1.0):
                    if self._total_avaliacoes >= self.max_avaliacoes:
                        break

                    tentativa = dict(ponto_atual)
                    tentativa[nome] = tentativa[nome] + direcao * passo
                    tentativa = self._normalizar_candidato(tentativa)

                    # Ao aumentar quantidade de tubos ou diametro, repara gaps se necessario
                    valido, _, _ = self._validar_candidato(tentativa)
                    if not valido:
                        tentativa = self._reparar_candidato(tentativa)

                    if self._chave_candidato(tentativa) == self._chave_candidato(
                        ponto_atual
                    ):
                        continue

                    reg_tentativa = self._avaliar(
                        tentativa, iteracao=iteracao, fase="busca_exploratoria"
                    )
                    if self._eh_melhor(reg_tentativa, registro_atual):
                        ponto_atual = dict(reg_tentativa["parametros"])
                        registro_atual = dict(reg_tentativa)
                        houve_melhoria = True
                        break

            # Passo de extrapolacao (Pattern Move de Hooke-Jeeves)
            if houve_melhoria and self._total_avaliacoes < self.max_avaliacoes:
                extrapolado = {}
                for nome in NOMES_VARIAVEIS:
                    extrapolado[nome] = ponto_atual[nome] + (
                        ponto_atual[nome] - ponto_base_iter[nome]
                    )
                extrapolado = self._normalizar_candidato(extrapolado)
                valido_ext, _, _ = self._validar_candidato(extrapolado)
                if not valido_ext:
                    extrapolado = self._reparar_candidato(extrapolado)

                if self._chave_candidato(extrapolado) != self._chave_candidato(
                    ponto_atual
                ):
                    reg_ext = self._avaliar(
                        extrapolado, iteracao=iteracao, fase="passo_padrao"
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
                print(
                    "  [Iter {}] Sem melhoria; reduzindo passos continuos "
                    "(passo relativo maximo = {:.5f}).".format(iteracao, passo_rel_max)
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
            "algoritmo": "Hibrido LHS Viavel + Pattern Search (Hooke-Jeeves) Misto-Inteiro",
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