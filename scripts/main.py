import os
import sys

from abaqus import *
from abaqusConstants import *
import caeModules
import step
import material
import section
import assembly
import interaction
import load
import mesh
import job

try:
    caminho_script = __file__
except NameError:
    caminho_script = sys._getframe().f_code.co_filename

diretorio_script = os.path.dirname(os.path.abspath(caminho_script))
if diretorio_script not in sys.path:
    sys.path.insert(0, diretorio_script)

from constantes import CONSTANTES
from entrada_parametros import EntradaParametros
from geometria_bloco import ConstrutorGeometriaBloco
from simulacao_termica import SimulacaoTransferenciaCalor
from validacao import Validador

# Modos disponiveis: 'unico', 'parametrico', 'otimizacao', 'validacao'
MODO_EXECUCAO = "unico"


def executar_simulacao(
    largura=None,
    altura=None,
    comprimento=None,
    furos_na_linha=None,
    furos_na_coluna=None,
    diametro_tubo_frio=None,
    diametro_tubo_quente=None,
    matriz_secoes=None,
    nome_modelo="Model-1",
    nome_peca="Bloco_Particionado",
    nome_job=None,
    retornar_simulacao=False,
    abrir_visualizacao=True,
    limpar_mdb=False,
    limpar_arquivos_job=False,
    manter_odb=False,
):
    padrao = CONSTANTES["PARAMETROS_PADRAO"]
    if largura is None:
        largura = padrao["largura"]
    if altura is None:
        altura = padrao["altura"]
    if comprimento is None:
        comprimento = padrao["comprimento"]
    if furos_na_linha is None:
        furos_na_linha = padrao["furos_na_linha"]
    if furos_na_coluna is None:
        furos_na_coluna = padrao["furos_na_coluna"]
    if diametro_tubo_frio is None:
        diametro_tubo_frio = padrao["diametro_tubo_frio"]
    if diametro_tubo_quente is None:
        diametro_tubo_quente = padrao["diametro_tubo_quente"]
    if matriz_secoes is None:
        matriz_secoes = EntradaParametros.gerar_matriz_padrao(
            furos_na_linha, furos_na_coluna
        )

    erro = EntradaParametros.validar_geometria(
        largura,
        altura,
        comprimento,
        furos_na_linha,
        furos_na_coluna,
        diametro_tubo_frio,
        diametro_tubo_quente,
        matriz_secoes,
    )
    if erro:
        raise ValueError(erro)

    geometria = ConstrutorGeometriaBloco(
        largura,
        altura,
        comprimento,
        furos_na_linha,
        furos_na_coluna,
        diametro_tubo_frio,
        diametro_tubo_quente,
        matriz_secoes,
        nome_modelo,
        nome_peca,
    ).criar()
    simulacao = SimulacaoTransferenciaCalor(
        geometria,
        matriz_secoes,
        comprimento,
        nome_modelo,
        nome_job=nome_job,
        abrir_visualizacao=abrir_visualizacao,
        limpar_mdb=limpar_mdb,
        limpar_arquivos_job=limpar_arquivos_job,
        manter_odb=manter_odb,
    )
    simulacao.executar()
    if retornar_simulacao:
        return simulacao
    return simulacao.peca


def _obter_modo_execucao():
    modos_validos = ("unico", "parametrico", "otimizacao", "validacao")
    for arg in sys.argv[1:]:
        arg_limpo = arg.strip().lower()
        if arg_limpo in modos_validos:
            return arg_limpo
        if arg_limpo.startswith("--modo="):
            modo = arg_limpo.split("=", 1)[1]
            if modo in modos_validos:
                return modo
    return MODO_EXECUCAO


def _executar_modo_unico(parametros=None):
    if parametros:
        return executar_simulacao(
            *parametros,
            abrir_visualizacao=True,
            limpar_mdb=False,
            limpar_arquivos_job=False,
            manter_odb=True
        )
    return executar_simulacao(
        abrir_visualizacao=True,
        limpar_mdb=False,
        limpar_arquivos_job=False,
        manter_odb=True,
    )


def _executar_modo_parametrico():
    from estudo_parametrico import EstudoParametrico

    estudo = EstudoParametrico(executar_simulacao=executar_simulacao)
    estudo.executar()


def _executar_modo_otimizacao():
    from otimizacao import OtimizadorTrocadorCalor

    otimizador = OtimizadorTrocadorCalor(executar_simulacao=executar_simulacao)
    otimizador.executar()


def _executar_modo_validacao():
    try:
        parametros = EntradaParametros.obter_parametros_terminal()
    except (EOFError, SystemError):
        parametros = EntradaParametros.obter_parametros_cae()

    if parametros is not None:
        Validador(
            parametros,
            numero_execucoes=3,
            caminho_csv="temperaturas_validacao.csv",
        ).executar()


if __name__ == "__main__":
    modo = _obter_modo_execucao()
    print("\nModo de execucao selecionado: '{}'".format(modo))

    if modo == "unico":
        _executar_modo_unico()
    elif modo == "parametrico":
        _executar_modo_parametrico()
    elif modo == "otimizacao":
        _executar_modo_otimizacao()
    elif modo == "validacao":
        _executar_modo_validacao()
    else:
        raise ValueError(
            "Modo de execucao invalido: '{}'. "
            "Use 'unico', 'parametrico', 'otimizacao' ou 'validacao'.".format(modo)
        )
