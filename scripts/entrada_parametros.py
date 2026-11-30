from constantes import CONSTANTES

try:
    ler_texto = raw_input
except NameError:
    ler_texto = input


class EntradaParametros:
    @staticmethod
    def pedir_float(mensagem, padrao):
        while True:
            entrada = ler_texto("{} [{}]: ".format(mensagem, padrao)).strip()
            if entrada == "":
                return float(padrao)
            try:
                valor = float(entrada.replace(",", "."))
                if valor <= 0.0:
                    print("  -> Erro: o valor deve ser maior que zero.")
                    continue
                return valor
            except ValueError:
                print("  -> Erro: digite um numero valido.")

    @staticmethod
    def pedir_int(mensagem, padrao):
        while True:
            entrada = ler_texto("{} [{}]: ".format(mensagem, padrao)).strip()
            if entrada == "":
                return int(padrao)
            try:
                valor = int(entrada)
                if valor < 1:
                    print("  -> Erro: a quantidade deve ser pelo menos 1.")
                    continue
                return valor
            except ValueError:
                print("  -> Erro: digite um numero inteiro valido.")

    @staticmethod
    def gerar_matriz_padrao(furos_na_linha, furos_na_coluna):
        matriz = []
        indice = 0
        for _ in range(furos_na_coluna):
            linha = []
            for _ in range(furos_na_linha):
                linha.append(indice % 2)
                indice += 1
            matriz.append(linha)
        return matriz

    @staticmethod
    def interpretar_linha_matriz(texto, tamanho_esperado):
        limpo = texto.replace(",", " ").replace("[", " ").replace("]", " ").strip()
        partes = limpo.split()
        if (
            len(partes) == 1
            and len(partes[0]) == tamanho_esperado
            and all(c in ('0', '1') for c in partes[0])
        ):
            return [int(c) for c in partes[0]]

        if len(partes) != tamanho_esperado:
            raise ValueError(
                "A linha deve conter exatamente {} valores (0 ou 1).".format(tamanho_esperado)
            )

        valores = []
        for parte in partes:
            if parte not in ('0', '1'):
                raise ValueError("Use apenas 0 (frio) ou 1 (quente).")
            valores.append(int(parte))
        return valores

    @staticmethod
    def validar_geometria(
        largura,
        altura,
        comprimento,
        furos_na_linha,
        furos_na_coluna,
        diametro_tubo_frio,
        diametro_tubo_quente,
        matriz_secoes=None
    ):
        if largura <= 0.0 or altura <= 0.0 or comprimento <= 0.0:
            return "As dimensoes do bloco devem ser maiores que zero."
        if furos_na_linha < 1 or furos_na_coluna < 1:
            return "A quantidade de tubos na linha e na coluna deve ser pelo menos 1."
        if diametro_tubo_frio <= 0.0 or diametro_tubo_quente <= 0.0:
            return "Os diametros dos tubos devem ser maiores que zero."

        gap_minimo = CONSTANTES['GAP_MINIMO']
        if matriz_secoes is not None:
            if len(matriz_secoes) != furos_na_coluna:
                return "A matriz deve ter {} linhas (tubos na coluna).".format(furos_na_coluna)
            for linha in matriz_secoes:
                if len(linha) != furos_na_linha:
                    return "Cada linha da matriz deve ter {} colunas (tubos na linha).".format(
                        furos_na_linha
                    )
                for valor in linha:
                    if valor not in (0, 1):
                        return "A matriz deve conter apenas 0 (frio) ou 1 (quente)."

            for indice_linha, linha in enumerate(matriz_secoes):
                diametros_linha = [
                    diametro_tubo_frio if valor == 0 else diametro_tubo_quente
                    for valor in linha
                ]
                largura_necessaria = sum(diametros_linha) + gap_minimo * (furos_na_linha + 1)
                if largura_necessaria > largura:
                    return (
                        "A linha {} exige largura {:.4f} considerando os diametros e gaps; "
                        "largura disponivel {:.4f}."
                    ).format(indice_linha + 1, largura_necessaria, largura)

            for indice_coluna in range(furos_na_linha):
                diametros_coluna = [
                    diametro_tubo_frio if matriz_secoes[indice_linha][indice_coluna] == 0
                    else diametro_tubo_quente
                    for indice_linha in range(furos_na_coluna)
                ]
                altura_necessaria = sum(diametros_coluna) + gap_minimo * (furos_na_coluna + 1)
                if altura_necessaria > altura:
                    return (
                        "A coluna {} exige altura {:.4f} considerando os diametros e gaps; "
                        "altura disponivel {:.4f}."
                    ).format(indice_coluna + 1, altura_necessaria, altura)
        return None

    @staticmethod
    def obter_parametros_terminal():
        print("\n" + "=" * 60)
        print("PARAMETROS DO BLOCO PARTICIONADO (Enter = valor padrao)")
        print("=" * 60)
        padrao = CONSTANTES['PARAMETROS_PADRAO']

        while True:
            largura = EntradaParametros.pedir_float(
                "Largura do bloco (eixo X)", padrao['largura']
            )
            altura = EntradaParametros.pedir_float(
                "Altura do bloco (eixo Y)", padrao['altura']
            )
            comprimento = EntradaParametros.pedir_float(
                "Comprimento/profundidade do bloco (eixo Z)", padrao['comprimento']
            )
            furos_na_linha = EntradaParametros.pedir_int(
                "Quantidade de tubos na linha (horizontal / eixo X)",
                padrao['furos_na_linha']
            )
            furos_na_coluna = EntradaParametros.pedir_int(
                "Quantidade de tubos na coluna (vertical / eixo Y)",
                padrao['furos_na_coluna']
            )
            diametro_tubo_frio = EntradaParametros.pedir_float(
                "Diametro do tubo frio", padrao['diametro_tubo_frio']
            )
            diametro_tubo_quente = EntradaParametros.pedir_float(
                "Diametro do tubo quente", padrao['diametro_tubo_quente']
            )
            erro = EntradaParametros.validar_geometria(
                largura,
                altura,
                comprimento,
                furos_na_linha,
                furos_na_coluna,
                diametro_tubo_frio,
                diametro_tubo_quente
            )
            if erro:
                print("\n[AVISO] {}\nInforme os valores novamente.\n".format(erro))
                continue

            print("\nMatriz de secoes dos tubos (0 = frio, 1 = quente):")
            print(
                "Digite {} valores por linha separados por espaco (de cima para baixo).".format(
                    furos_na_linha
                )
            )
            matriz_padrao = EntradaParametros.gerar_matriz_padrao(
                furos_na_linha, furos_na_coluna
            )
            matriz_secoes = []
            for indice, linha_padrao in enumerate(matriz_padrao):
                padrao_texto = " ".join(str(valor) for valor in linha_padrao)
                while True:
                    entrada = ler_texto(
                        "  Linha {} [{}]: ".format(indice + 1, padrao_texto)
                    ).strip()
                    if entrada == "":
                        matriz_secoes.append(linha_padrao)
                        break
                    try:
                        matriz_secoes.append(
                            EntradaParametros.interpretar_linha_matriz(
                                entrada, furos_na_linha
                            )
                        )
                        break
                    except ValueError as erro_linha:
                        print("  -> Erro: {}".format(erro_linha))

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
                print("\n[AVISO] {}\nInforme os valores novamente.\n".format(erro))
                continue

            return (
                largura,
                altura,
                comprimento,
                furos_na_linha,
                furos_na_coluna,
                diametro_tubo_frio,
                diametro_tubo_quente,
                matriz_secoes
            )

    @staticmethod
    def obter_parametros_cae():
        from abaqus import getInputs

        padrao = CONSTANTES['PARAMETROS_PADRAO']
        valores = [
            str(padrao['largura']),
            str(padrao['altura']),
            str(padrao['comprimento']),
            str(padrao['furos_na_linha']),
            str(padrao['furos_na_coluna']),
            str(padrao['diametro_tubo_frio']),
            str(padrao['diametro_tubo_quente']),
        ]
        aviso = 'Informe os parametros geometricos do bloco:'

        while True:
            campos = (
                ('Largura do bloco (eixo X):', valores[0]),
                ('Altura do bloco (eixo Y):', valores[1]),
                ('Comprimento/profundidade do eixo Z:', valores[2]),
                ('Tubos na linha (horizontal / X):', valores[3]),
                ('Tubos na coluna (vertical / Y):', valores[4]),
                ('Diametro do tubo frio:', valores[5]),
                ('Diametro do tubo quente:', valores[6]),
            )
            resultado = getInputs(
                fields=campos,
                label=aviso,
                dialogTitle='Parametros do Bloco Particionado'
            )
            if resultado is None:
                return None

            valores = list(resultado)
            try:
                largura = float(resultado[0].replace(",", "."))
                altura = float(resultado[1].replace(",", "."))
                comprimento = float(resultado[2].replace(",", "."))
                furos_na_linha = int(resultado[3])
                furos_na_coluna = int(resultado[4])
                diametro_tubo_frio = float(resultado[5].replace(",", "."))
                diametro_tubo_quente = float(resultado[6].replace(",", "."))
            except ValueError:
                aviso = 'Erro de formato: digite apenas numeros validos.'
                continue

            erro = EntradaParametros.validar_geometria(
                largura,
                altura,
                comprimento,
                furos_na_linha,
                furos_na_coluna,
                diametro_tubo_frio,
                diametro_tubo_quente
            )
            if erro:
                aviso = 'ERRO: ' + erro
                continue
            break

        matriz_padrao = EntradaParametros.gerar_matriz_padrao(
            furos_na_linha, furos_na_coluna
        )
        linhas_texto = [" ".join(str(valor) for valor in linha) for linha in matriz_padrao]
        aviso_matriz = (
            'Matriz de secoes (0 = frio, 1 = quente) - {} valores por linha:'
        ).format(furos_na_linha)

        while True:
            campos_matriz = tuple(
                ('Linha {} (de cima para baixo):'.format(indice + 1), linhas_texto[indice])
                for indice in range(furos_na_coluna)
            )
            resultado_matriz = getInputs(
                fields=campos_matriz,
                label=aviso_matriz,
                dialogTitle='Matriz de Secoes (0 = Frio, 1 = Quente)'
            )
            if resultado_matriz is None:
                return None

            linhas_texto = list(resultado_matriz)
            try:
                matriz_secoes = [
                    EntradaParametros.interpretar_linha_matriz(
                        resultado_matriz[indice], furos_na_linha
                    )
                    for indice in range(furos_na_coluna)
                ]
            except ValueError as erro_matriz:
                aviso_matriz = 'ERRO: ' + str(erro_matriz)
                continue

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
                aviso_matriz = 'ERRO: ' + erro
                continue

            return (
                largura,
                altura,
                comprimento,
                furos_na_linha,
                furos_na_coluna,
                diametro_tubo_frio,
                diametro_tubo_quente,
                matriz_secoes
            )
