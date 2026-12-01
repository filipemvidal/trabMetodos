import csv
import datetime
import numbers
import sys


NOMES_PARAMETROS = (
    'largura',
    'altura',
    'comprimento',
    'furos_na_linha',
    'furos_na_coluna',
    'diametro_tubo_frio',
    'diametro_tubo_quente',
    'matriz_secoes',
)


class Validador:
    def __init__(
        self,
        parametros,
        numero_execucoes,
        caminho_csv='temperaturas_validacao.csv'
    ):
        if (
            isinstance(numero_execucoes, bool)
            or not isinstance(numero_execucoes, numbers.Integral)
            or numero_execucoes <= 0
        ):
            raise ValueError(
                'numero_execucoes deve ser um inteiro positivo.'
            )
        if not isinstance(parametros, (tuple, list)):
            raise TypeError(
                'parametros deve ser a tupla ou lista retornada '
                'por EntradaParametros.'
            )
        if len(parametros) != len(NOMES_PARAMETROS):
            raise ValueError(
                'parametros deve conter exatamente {} valores.'.format(
                    len(NOMES_PARAMETROS)
                )
            )

        self.parametros = dict(zip(NOMES_PARAMETROS, parametros))
        self.numero_execucoes = int(numero_execucoes)
        self.caminho_csv = caminho_csv
        self.identificador = datetime.datetime.now().strftime(
            '%Y%m%d_%H%M%S_%f'
        )

    def executar(self):
        from main import executar_simulacao

        resultados_execucoes = []
        medias_das_medias = []
        tubos_quentes = None

        for indice_execucao in range(1, self.numero_execucoes + 1):
            sufixo = '{}_{:03d}'.format(
                self.identificador,
                indice_execucao
            )
            argumentos = dict(self.parametros)
            argumentos.update({
                'nome_modelo': 'ModeloValidacao_{}'.format(sufixo),
                'nome_peca': 'BlocoValidacao_{}'.format(sufixo),
                'nome_job': 'JobValidacao_{}'.format(sufixo),
                'retornar_simulacao': True,
                'abrir_visualizacao': False,
            })

            print(
                '\nExecutando simulacao {} de {}...'.format(
                    indice_execucao, self.numero_execucoes
                )
            )
            simulacao = executar_simulacao(**argumentos)
            if simulacao.resultados is None:
                raise RuntimeError(
                    'A simulacao {} nao retornou resultados.'.format(
                        indice_execucao
                    )
                )

            resultado = simulacao.resultados
            temperaturas_por_tubo = dict(
                (
                    item['tubo'],
                    item['temperatura_media_saida']
                )
                for item in resultado['T_tubos']
            )
            tubos_execucao = sorted(temperaturas_por_tubo.keys())
            if tubos_quentes is None:
                tubos_quentes = tubos_execucao
            elif tubos_execucao != tubos_quentes:
                raise RuntimeError(
                    'A quantidade ou identificacao dos tubos quentes '
                    'mudou entre as simulacoes.'
                )
            if len(temperaturas_por_tubo) != len(resultado['T_tubos']):
                raise RuntimeError(
                    'A simulacao retornou identificadores de tubo duplicados.'
                )

            resultados_execucoes.append(temperaturas_por_tubo)
            medias_das_medias.append(resultado['T_media'])

        self._salvar_csv(
            tubos_quentes,
            resultados_execucoes,
            medias_das_medias
        )
        return {
            'caminho_csv': self.caminho_csv,
            'tubos_quentes': tubos_quentes,
            'temperaturas_por_execucao': resultados_execucoes,
            'medias_das_medias': medias_das_medias,
        }

    def _salvar_csv(
        self,
        tubos_quentes,
        resultados_execucoes,
        medias_das_medias
    ):
        if sys.version_info[0] >= 3:
            arquivo = open(self.caminho_csv, 'w', newline='')
        else:
            arquivo = open(self.caminho_csv, 'wb')

        try:
            escritor = csv.writer(arquivo)
            cabecalho = ['Tubo/Resultado']
            cabecalho.extend(
                'Simulacao_{}'.format(indice)
                for indice in range(1, self.numero_execucoes + 1)
            )
            escritor.writerow(cabecalho)

            for numero_tubo in tubos_quentes:
                linha = ['Tubo_{}'.format(numero_tubo)]
                linha.extend(
                    resultado[numero_tubo]
                    for resultado in resultados_execucoes
                )
                escritor.writerow(linha)

            escritor.writerow(
                ['Media_das_medias'] + medias_das_medias
            )
        finally:
            arquivo.close()
