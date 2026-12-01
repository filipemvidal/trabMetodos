import os
import sys
import csv
import math

try:
    from constantes import CONSTANTES
except ImportError:
    CONSTANTES = {'JOB': {'nome_padrao': 'Job_TransferenciaDeCalor'}}

NOME_PASSO = 'TransferenciaDeCalor'
NOME_INSTANCIA = 'Instancia_Bloco'


def garantir_pasta(pasta):
    if not os.path.exists(pasta):
        os.makedirs(pasta)


def abrir_odb(caminho_odb):
    try:
        from odbAccess import openOdb
    except ImportError as erro:
        raise RuntimeError(
            f'O modulo odbAccess nao esta disponivel: {erro}. '
            f'Execute este script com o Python do Abaqus.'
        )
    return openOdb(path=caminho_odb, readOnly=True)


def achar_instancia(odb, nome_instancia=NOME_INSTANCIA):
    instances = odb.rootAssembly.instances
    chaves = instances.keys()

    for chave in chaves:
        if chave.lower() == nome_instancia.lower():
            return instances[chave]

    for chave in chaves:
        if nome_instancia.lower() in chave.lower():
            return instances[chave]

    if chaves:
        return instances[chaves[0]]

    return None


def construir_mapa_nos(instancia):
    mapa = {}
    if instancia is None:
        return mapa

    for no in instancia.nodes:
        mapa[no.label] = no.coordinates

    return mapa


def construir_mapa_elementos_nos(instancia):
    mapa = {}
    if instancia is None:
        return mapa

    for elemento in instancia.elements:
        try:
            mapa[elemento.label] = tuple(elemento.connectivity)
        except AttributeError:
            continue

    return mapa


def obter_ultimo_frame(odb, nome_passo=NOME_PASSO):
    if nome_passo and nome_passo in odb.steps.keys():
        passo = odb.steps[nome_passo]
    else:
        nomes_passos = odb.steps.keys()
        if not nomes_passos:
            raise RuntimeError('Nenhum step foi encontrado no arquivo ODB.')
        passo = odb.steps[nomes_passos[-1]]

    if not passo.frames:
        raise RuntimeError(f'O step "{passo.name}" nao possui frames.')

    indice_frame = len(passo.frames) - 1
    frame = passo.frames[-1]

    return passo, frame, indice_frame


def obter_campo(frame, nomes_possiveis):
    for nome in nomes_possiveis:
        if nome in frame.fieldOutputs.keys():
            return frame.fieldOutputs[nome], nome

    return None, None


def transformar_dado_em_valores(dado):
    if dado is None:
        return []

    try:
        return [float(item) for item in dado]
    except TypeError:
        try:
            return [float(dado)]
        except (TypeError, ValueError):
            return []
    except ValueError:
        return []


def magnitude_de_lista(lista):
    if not lista:
        return None

    if len(lista) == 1:
        return lista[0]

    return math.sqrt(sum(valor * valor for valor in lista))


def estatisticas(valores):
    valores = [v for v in valores if v is not None]

    if not valores:
        return 0, None, None, None

    minimo = min(valores)
    maximo = max(valores)
    media = sum(valores) / float(len(valores))

    return len(valores), minimo, maximo, media


def salvar_csv(caminho, linhas, campos=None):
    if campos is None:
        if linhas:
            campos = list(linhas[0].keys())
        else:
            campos = []

    with open(caminho, 'w', newline='', encoding='utf-8') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)

        if campos:
            escritor.writeheader()

        for linha in linhas:
            linha_normalizada = {}
            for campo in campos:
                valor = linha.get(campo)
                if valor is None:
                    valor = ''
                linha_normalizada[campo] = valor

            escritor.writerow(linha_normalizada)


def descricao_campos(frame):
    descricoes = []

    for nome in sorted(frame.fieldOutputs.keys()):
        campo = frame.fieldOutputs[nome]
        localizacao = getattr(campo, 'location', 'SEM_LOCALIZACAO')
        descricoes.append(f'{nome}:{localizacao}')

    return ';'.join(descricoes)


def obter_nomes_temperatura(frame):
    nomes = []
    preferidos = ('NT11', 'NT', 'TEMP11', 'TEMP')
    chaves = list(frame.fieldOutputs.keys())

    for nome in preferidos:
        if nome in chaves and nome not in nomes:
            nomes.append(nome)

    for nome in chaves:
        nome_maiusculo = nome.upper()
        if (nome_maiusculo.startswith('NT') or nome_maiusculo.startswith('TEMP')) and nome not in nomes:
            nomes.append(nome)

    return nomes


def obter_variantes_do_campo(campo):
    variantes = [campo]

    try:
        for variante in campo.components:
            variantes.append(variante)
    except Exception:
        pass

    return variantes


def tentar_subset_nodal(campo):
    NODAL = None

    try:
        from odbAccess import NODAL
    except ImportError:
        try:
            from abaqusConstants import NODAL
        except ImportError:
            NODAL = None

    if NODAL is None:
        return None

    try:
        subset = campo.getSubset(position=NODAL)
    except Exception:
        return None

    for valor in subset.values:
        try:
            if int(getattr(valor, 'nodeLabel', 0)) > 0:
                return subset
        except (TypeError, ValueError):
            continue

    return None


def extrair_valores_temperatura_do_campo(campo, mapa_nos, mapa_elementos, nome_campo):
    soma_no = {}
    contagem_no = {}
    soma_elemento = {}
    contagem_elemento = {}

    for valor in campo.values:
        dados = transformar_dado_em_valores(getattr(valor, 'data', None))
        valor_scalar = magnitude_de_lista(dados)

        if valor_scalar is None:
            continue

        try:
            rotulo_no = int(getattr(valor, 'nodeLabel', 0))
        except (TypeError, ValueError):
            rotulo_no = 0

        if rotulo_no > 0:
            soma_no[rotulo_no] = soma_no.get(rotulo_no, 0.0) + valor_scalar
            contagem_no[rotulo_no] = contagem_no.get(rotulo_no, 0) + 1
            continue

        try:
            rotulo_elemento = int(getattr(valor, 'elementLabel', 0))
        except (TypeError, ValueError):
            rotulo_elemento = 0

        if rotulo_elemento > 0:
            soma_elemento[rotulo_elemento] = soma_elemento.get(rotulo_elemento, 0.0) + valor_scalar
            contagem_elemento[rotulo_elemento] = contagem_elemento.get(rotulo_elemento, 0) + 1

    if soma_no:
        linhas = []
        valores_por_no = {}

        for rotulo_no in sorted(soma_no):
            media_no = soma_no[rotulo_no] / contagem_no[rotulo_no]
            valores_por_no[rotulo_no] = media_no

            coordenadas = mapa_nos.get(rotulo_no)
            if coordenadas:
                x = coordenadas[0]
                y = coordenadas[1]
                z = coordenadas[2]
            else:
                x = ''
                y = ''
                z = ''

            linhas.append(
                {
                    'No': rotulo_no,
                    'X': x,
                    'Y': y,
                    'Z': z,
                    'Variavel': nome_campo,
                    'Valor': media_no,
                }
            )

        return linhas, valores_por_no, nome_campo

    if soma_elemento:
        soma_no = {}
        contagem_no = {}

        for rotulo_elemento, soma in soma_elemento.items():
            media_elemento = soma / contagem_elemento[rotulo_elemento]
            nos = mapa_elementos.get(rotulo_elemento, [])

            for no in nos:
                soma_no[no] = soma_no.get(no, 0.0) + media_elemento
                contagem_no[no] = contagem_no.get(no, 0) + 1

        linhas = []
        valores_por_no = {}

        for rotulo_no in sorted(soma_no):
            media_no = soma_no[rotulo_no] / contagem_no[rotulo_no]
            valores_por_no[rotulo_no] = media_no

            coordenadas = mapa_nos.get(rotulo_no)
            if coordenadas:
                x = coordenadas[0]
                y = coordenadas[1]
                z = coordenadas[2]
            else:
                x = ''
                y = ''
                z = ''

            linhas.append(
                {
                    'No': rotulo_no,
                    'X': x,
                    'Y': y,
                    'Z': z,
                    'Variavel': f'{nome_campo}_MEDIA_NODAL',
                    'Valor': media_no,
                }
            )

        return linhas, valores_por_no, f'{nome_campo}_MEDIA_NODAL'

    return [], {}, None


def tentar_extrair_campo(campo, mapa_nos, mapa_elementos, nome_campo):
    try:
        return extrair_valores_temperatura_do_campo(
            campo,
            mapa_nos,
            mapa_elementos,
            nome_campo
        )
    except Exception:
        return [], {}, None


def extrair_temperatura_nodal(frame, instancia):
    mapa_nos = construir_mapa_nos(instancia)
    mapa_elementos = construir_mapa_elementos_nos(instancia)
    nomes = obter_nomes_temperatura(frame)

    for nome in nomes:
        campo = frame.fieldOutputs[nome]

        for variante in obter_variantes_do_campo(campo):
            linhas, valores, nome_usado = tentar_extrair_campo(
                variante,
                mapa_nos,
                mapa_elementos,
                nome
            )

            if linhas:
                return linhas, valores, nome_usado

        subset = tentar_subset_nodal(campo)
        if subset is not None:
            linhas, valores, nome_usado = tentar_extrair_campo(
                subset,
                mapa_nos,
                mapa_elementos,
                nome
            )

            if linhas:
                return linhas, valores, nome_usado

    campos_disponiveis = descricao_campos(frame)
    print(
        f'Erro: nenhum campo de temperatura nodal foi encontrado. '
        f'Campos disponiveis: {campos_disponiveis}'
    )

    return [], {}, None


def extrair_fluxo_calor_elementar(frame):
    campo, nome_campo = obter_campo(frame, ('HFL',))

    if campo is None:
        print('Aviso: campo de fluxo de calor (HFL) nao encontrado.')
        return [], {}

    linhas = []
    valores_por_elemento = {}

    for valor in campo.values:
        try:
            rotulo_elemento = int(valor.elementLabel)
        except (AttributeError, TypeError, ValueError):
            continue

        if rotulo_elemento <= 0:
            continue

        dados = transformar_dado_em_valores(valor.data)
        magnitude = magnitude_de_lista(dados)

        if magnitude is None:
            continue

        ponto_integracao = getattr(valor, 'integrationPoint', '')
        componentes = ';'.join(str(v) for v in dados)

        linhas.append(
            {
                'Elemento': rotulo_elemento,
                'PontoIntegracao': ponto_integracao,
                'Variavel': nome_campo,
                'Magnitude': magnitude,
                'Componentes': componentes,
            }
        )

        valores_por_elemento.setdefault(rotulo_elemento, []).append(magnitude)

    return linhas, valores_por_elemento


def linhas_info_gerais(caminho_odb, passo, indice_frame, nome_campo_temperatura, campos_disponiveis):
    return [
        {
            'Campo': 'Arquivo ODB',
            'Valor': caminho_odb,
        },
        {
            'Campo': 'Step',
            'Valor': passo.name,
        },
        {
            'Campo': 'Frame final',
            'Valor': indice_frame,
        },
        {
            'Campo': 'Campo de temperatura usado',
            'Valor': nome_campo_temperatura or 'NAO_ENCONTRADO',
        },
        {
            'Campo': 'Campos disponiveis',
            'Valor': campos_disponiveis,
        },
    ]


def resumo_global(linhas_temperatura, linhas_fluxo, nome_campo_temperatura):
    linhas = []

    if linhas_temperatura:
        valores = [
            linha['Valor']
            for linha in linhas_temperatura
            if linha['Valor'] is not None
        ]

        quantidade, minimo, maximo, media = estatisticas(valores)

        linhas.append(
            {
                'Variavel': nome_campo_temperatura or 'TEMPERATURA',
                'Quantidade': quantidade,
                'Minimo': minimo,
                'Maximo': maximo,
                'Media': media,
            }
        )

    if linhas_fluxo:
        valores = [
            linha['Magnitude']
            for linha in linhas_fluxo
            if linha['Magnitude'] is not None
        ]

        quantidade, minimo, maximo, media = estatisticas(valores)

        linhas.append(
            {
                'Variavel': 'HFL_MAG',
                'Quantidade': quantidade,
                'Minimo': minimo,
                'Maximo': maximo,
                'Media': media,
            }
        )

    return linhas


def numero_do_tubo(nome_set):
    try:
        base = nome_set.upper().split('SET_TUBO_')[-1]
        return int(base)
    except Exception:
        return 999999


def listar_sets_tubo(odb, instancia):
    nomes = []

    if instancia is not None:
        for nome in instancia.elementSets.keys():
            if nome.upper().startswith('SET_TUBO_'):
                if nome not in nomes:
                    nomes.append(nome)

    for nome in odb.rootAssembly.elementSets.keys():
        if nome.upper().startswith('SET_TUBO_'):
            if nome not in nomes:
                nomes.append(nome)

    return sorted(nomes, key=numero_do_tubo)


def obter_set_elementos(odb, instancia, nome_set):
    if instancia is not None:
        if nome_set in instancia.elementSets.keys():
            return instancia.elementSets[nome_set]

        nome_maiusculo = nome_set.upper()
        if nome_maiusculo in instancia.elementSets.keys():
            return instancia.elementSets[nome_maiusculo]

    if nome_set in odb.rootAssembly.elementSets.keys():
        return odb.rootAssembly.elementSets[nome_set]

    nome_maiusculo = nome_set.upper()
    if nome_maiusculo in odb.rootAssembly.elementSets.keys():
        return odb.rootAssembly.elementSets[nome_maiusculo]

    return None


def resumo_por_tubo(odb, instancia, valores_por_no, valores_fluxo_por_elemento):
    linhas = []
    nomes_sets = listar_sets_tubo(odb, instancia)

    for nome_set in nomes_sets:
        set_elementos = obter_set_elementos(odb, instancia, nome_set)

        if set_elementos is None:
            continue

        labels_nos = set()
        labels_elementos = set()

        for elemento in set_elementos.elements:
            try:
                labels_elementos.add(elemento.label)
            except AttributeError:
                pass

            try:
                labels_nos.update(elemento.connectivity)
            except AttributeError:
                pass

        valores_temperatura = [
            valores_por_no[label]
            for label in labels_nos
            if label in valores_por_no
        ]

        valores_fluxo = []
        for label_elemento in labels_elementos:
            valores_fluxo.extend(
                valores_fluxo_por_elemento.get(label_elemento, [])
            )

        qtd_temp, temp_min, temp_max, temp_media = estatisticas(valores_temperatura)
        qtd_fluxo, fluxo_min, fluxo_max, fluxo_media = estatisticas(valores_fluxo)

        linhas.append(
            {
                'Set': nome_set,
                'Nos': len(labels_nos),
                'Elementos': len(labels_elementos),
                'Temp_Min': temp_min,
                'Temp_Max': temp_max,
                'Temp_Media': temp_media,
                'HFL_Mag_Min': fluxo_min,
                'HFL_Mag_Max': fluxo_max,
                'HFL_Mag_Media': fluxo_media,
            }
        )

    return linhas


def extrair_odb_para_csv(
    caminho_odb,
    pasta_saida='resultados',
    nome_instancia=NOME_INSTANCIA,
    nome_passo=NOME_PASSO
):
    if not os.path.exists(caminho_odb):
        if not caminho_odb.lower().endswith('.odb'):
            candidato = f'{caminho_odb}.odb'
            if os.path.exists(candidato):
                caminho_odb = candidato

    if not os.path.exists(caminho_odb):
        raise SystemExit(f'Arquivo ODB nao encontrado: {caminho_odb}')

    garantir_pasta(pasta_saida)

    print(f'Abrindo ODB: {caminho_odb}')
    odb = abrir_odb(caminho_odb)

    try:
        instancia = achar_instancia(odb, nome_instancia)
        passo, frame, indice_frame = obter_ultimo_frame(odb, nome_passo)
        campos_disponiveis = descricao_campos(frame)

        print(f'Step usado: {passo.name}')
        print(f'Frame usado: {indice_frame}')

        linhas_temperatura, valores_por_no, nome_campo_temperatura = extrair_temperatura_nodal(frame, instancia)

        if not linhas_temperatura:
            print(
                f'Aviso: nenhum valor de temperatura nodal foi extraido. '
                f'Campos disponiveis: {campos_disponiveis}'
            )

        linhas_fluxo, valores_fluxo_por_elemento = extrair_fluxo_calor_elementar(frame)

        info = linhas_info_gerais(
            caminho_odb,
            passo,
            indice_frame,
            nome_campo_temperatura,
            campos_disponiveis
        )

        resumo_geral = resumo_global(
            linhas_temperatura,
            linhas_fluxo,
            nome_campo_temperatura
        )

        resumo_tubos = resumo_por_tubo(
            odb,
            instancia,
            valores_por_no,
            valores_fluxo_por_elemento
        )

        salvar_csv(
            os.path.join(pasta_saida, '00_info_gerais.csv'),
            info,
            campos=['Campo', 'Valor']
        )

        salvar_csv(
            os.path.join(pasta_saida, '01_resumo_geral.csv'),
            resumo_geral,
            campos=['Variavel', 'Quantidade', 'Minimo', 'Maximo', 'Media']
        )

        salvar_csv(
            os.path.join(pasta_saida, '02_resumo_por_tubo.csv'),
            resumo_tubos,
            campos=[
                'Set',
                'Nos',
                'Elementos',
                'Temp_Min',
                'Temp_Max',
                'Temp_Media',
                'HFL_Mag_Min',
                'HFL_Mag_Max',
                'HFL_Mag_Media',
            ]
        )

        salvar_csv(
            os.path.join(pasta_saida, '03_temperaturas_nos.csv'),
            linhas_temperatura,
            campos=['No', 'X', 'Y', 'Z', 'Variavel', 'Valor']
        )

        salvar_csv(
            os.path.join(pasta_saida, '04_fluxo_calor_elementos.csv'),
            linhas_fluxo,
            campos=[
                'Elemento',
                'PontoIntegracao',
                'Variavel',
                'Magnitude',
                'Componentes',
            ]
        )

        print(f'Arquivos CSV gerados em: {os.path.abspath(pasta_saida)}')

    finally:
        odb.close()


if __name__ == '__main__':
    nome_job = CONSTANTES['JOB']['nome_padrao']
    caminho_odb = sys.argv[1] if len(sys.argv) > 1 else f'{nome_job}.odb'
    pasta_saida = sys.argv[2] if len(sys.argv) > 2 else 'resultados'

    extrair_odb_para_csv(
        caminho_odb=caminho_odb,
        pasta_saida=pasta_saida,
        nome_instancia=NOME_INSTANCIA,
        nome_passo=NOME_PASSO
    )