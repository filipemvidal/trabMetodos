import os
import sys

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

def executar_simulacao(
    largura=None,
    altura=None,
    comprimento=None,
    furos_na_linha=None,
    furos_na_coluna=None,
    diametro_tubo_frio=None,
    diametro_tubo_quente=None,
    matriz_secoes=None,
    nome_modelo='Model-1',
    nome_peca='Bloco_Particionado',
    nome_job=None,
    retornar_simulacao=False,
    abrir_visualizacao=True
):
    padrao = CONSTANTES['PARAMETROS_PADRAO']
    if largura is None:
        largura = padrao['largura']
    if altura is None:
        altura = padrao['altura']
    if comprimento is None:
        comprimento = padrao['comprimento']
    if furos_na_linha is None:
        furos_na_linha = padrao['furos_na_linha']
    if furos_na_coluna is None:
        furos_na_coluna = padrao['furos_na_coluna']
    if diametro_tubo_frio is None:
        diametro_tubo_frio = padrao['diametro_tubo_frio']
    if diametro_tubo_quente is None:
        diametro_tubo_quente = padrao['diametro_tubo_quente']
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
        matriz_secoes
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
        nome_peca
    ).criar()
    simulacao = SimulacaoTransferenciaCalor(
        geometria,
        matriz_secoes,
        comprimento,
        nome_modelo,
        nome_job=nome_job,
        abrir_visualizacao=abrir_visualizacao
    )
    simulacao.executar()
    if retornar_simulacao:
        return simulacao
    return simulacao.peca


if __name__ == '__main__':
    try:
        parametros = EntradaParametros.obter_parametros_terminal()
    except (EOFError, SystemError):
        parametros = EntradaParametros.obter_parametros_cae()

    if parametros is not None:
        numero_execucoes = 3
        Validador(
            parametros,
            numero_execucoes=numero_execucoes,
            caminho_csv='temperaturas_validacao.csv'
        ).executar()
    
    # if parametros is not None:
    #     executar_simulacao(*parametros)

