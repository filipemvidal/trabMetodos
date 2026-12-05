from constantes import CONSTANTES

try:
    ler_texto = raw_input
except NameError:
    ler_texto = input


class EntradaParametros:
    _CAMPOS_GEOMETRIA = (
        ("largura", "Largura do bloco (eixo X)", "Largura do bloco (eixo X):", False),
        ("altura", "Altura do bloco (eixo Y)", "Altura do bloco (eixo Y):", False),
        (
            "comprimento",
            "Comprimento/profundidade do bloco (eixo Z)",
            "Comprimento/profundidade do eixo Z:",
            False,
        ),
        (
            "furos_na_linha",
            "Quantidade de tubos na linha (horizontal / eixo X)",
            "Tubos na linha (horizontal / X):",
            True,
        ),
        (
            "furos_na_coluna",
            "Quantidade de tubos na coluna (vertical / eixo Y)",
            "Tubos na coluna (vertical / Y):",
            True,
        ),
        (
            "diametro_tubo_frio",
            "Diametro do tubo frio",
            "Diametro do tubo frio:",
            False,
        ),
        (
            "diametro_tubo_quente",
            "Diametro do tubo quente",
            "Diametro do tubo quente:",
            False,
        ),
    )

    @staticmethod
    def _converter_float(texto):
        return float(texto.replace(",", "."))

    @staticmethod
    def _formatar_linha_matriz(linha):
        return " ".join(str(valor) for valor in linha)

    @staticmethod
    def _pedir_numero(
        mensagem, padrao, tipo, conversor, condicao_valida, erro_limite, erro_formato
    ):
        while True:
            entrada = ler_texto("{} [{}]: ".format(mensagem, padrao)).strip()
            if entrada == "":
                return tipo(padrao)
            try:
                valor = conversor(entrada)
                if not condicao_valida(valor):
                    print("  -> Erro: {}".format(erro_limite))
                    continue
                return valor
            except ValueError:
                print("  -> Erro: {}".format(erro_formato))

    @staticmethod
    def pedir_float(mensagem, padrao):
        return EntradaParametros._pedir_numero(
            mensagem,
            padrao,
            float,
            EntradaParametros._converter_float,
            lambda valor: valor > 0.0,
            "o valor deve ser maior que zero.",
            "digite um numero valido.",
        )

    @staticmethod
    def pedir_int(mensagem, padrao):
        return EntradaParametros._pedir_numero(
            mensagem,
            padrao,
            int,
            int,
            lambda valor: valor >= 1,
            "a quantidade deve ser pelo menos 1.",
            "digite um numero inteiro valido.",
        )

    @staticmethod
    def gerar_matriz_padrao(furos_na_linha, furos_na_coluna):
        return [
            [
                (indice_linha + indice_coluna) % 2
                for indice_coluna in range(furos_na_linha)
            ]
            for indice_linha in range(furos_na_coluna)
        ]

    @staticmethod
    def interpretar_linha_matriz(texto, tamanho_esperado):
        limpo = texto.replace(",", " ").replace("[", " ").replace("]", " ").strip()
        partes = limpo.split()
        if (
            len(partes) == 1
            and len(partes[0]) == tamanho_esperado
            and all(c in ("0", "1") for c in partes[0])
        ):
            return [int(c) for c in partes[0]]

        if len(partes) != tamanho_esperado:
            raise ValueError(
                "A linha deve conter exatamente {} valores (0 ou 1).".format(
                    tamanho_esperado
                )
            )

        valores = []
        for parte in partes:
            if parte not in ("0", "1"):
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
        matriz_secoes=None,
    ):
        if largura <= 0.0 or altura <= 0.0 or comprimento <= 0.0:
            return "As dimensoes do bloco devem ser maiores que zero."
        if furos_na_linha < 1 or furos_na_coluna < 1:
            return "A quantidade de tubos na linha e na coluna deve ser pelo menos 1."
        if diametro_tubo_frio <= 0.0 or diametro_tubo_quente <= 0.0:
            return "Os diametros dos tubos devem ser maiores que zero."

        gap_minimo = CONSTANTES["GAP_MINIMO"]

        if matriz_secoes is None:
            diametro_minimo = min(diametro_tubo_frio, diametro_tubo_quente)
            for dimensao, quantidade, rotulo_cap, rotulo in (
                (largura, furos_na_linha, "Largura", "largura"),
                (altura, furos_na_coluna, "Altura", "altura"),
            ):
                minimo_possivel = diametro_minimo * quantidade + gap_minimo * (
                    quantidade + 1
                )
                if minimo_possivel > dimensao:
                    return (
                        "{} insuficiente: mesmo usando apenas o menor diametro ({:.4f}), "
                        "a grade exige {:.4f}; {} disponivel {:.4f}."
                    ).format(
                        rotulo_cap, diametro_minimo, minimo_possivel, rotulo, dimensao
                    )
            return None

        if len(matriz_secoes) != furos_na_coluna:
            return "A matriz deve ter {} linhas (tubos na coluna).".format(
                furos_na_coluna
            )
        for linha in matriz_secoes:
            if len(linha) != furos_na_linha:
                return (
                    "Cada linha da matriz deve ter {} colunas (tubos na linha).".format(
                        furos_na_linha
                    )
                )
            for valor in linha:
                if valor not in (0, 1):
                    return "A matriz deve conter apenas 0 (frio) ou 1 (quente)."

        diametros = (diametro_tubo_frio, diametro_tubo_quente)
        larguras_colunas = [
            max(
                diametros[matriz_secoes[indice_linha][indice_coluna]]
                for indice_linha in range(furos_na_coluna)
            )
            for indice_coluna in range(furos_na_linha)
        ]
        alturas_linhas = [
            max(diametros[valor] for valor in linha) for linha in matriz_secoes
        ]

        for dimensao, tamanhos, quantidade, rotulo_dim, rotulo_eixo in (
            (largura, larguras_colunas, furos_na_linha, "largura", "coluna"),
            (altura, alturas_linhas, furos_na_coluna, "altura", "linha"),
        ):
            minimo = sum(tamanhos) + gap_minimo * (quantidade + 1)
            if minimo > dimensao:
                return (
                    "A grade exige {} minima {:.4f} considerando o maior diametro de cada "
                    "{} e os gaps; {} disponivel {:.4f}."
                ).format(rotulo_dim, minimo, rotulo_eixo, rotulo_dim, dimensao)

        return None

    @staticmethod
    def obter_parametros_terminal():
        print("\n" + "=" * 60)
        print("PARAMETROS DO BLOCO PARTICIONADO (Enter = valor padrao)")
        print("=" * 60)
        padrao = CONSTANTES["PARAMETROS_PADRAO"]

        while True:
            parametros = [
                (
                    EntradaParametros.pedir_int(rotulo_term, padrao[chave])
                    if eh_int
                    else EntradaParametros.pedir_float(rotulo_term, padrao[chave])
                )
                for chave, rotulo_term, _, eh_int in EntradaParametros._CAMPOS_GEOMETRIA
            ]
            erro = EntradaParametros.validar_geometria(*parametros)
            if erro:
                print("\n[AVISO] {}\nInforme os valores novamente.\n".format(erro))
                continue

            furos_na_linha = parametros[3]
            furos_na_coluna = parametros[4]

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
                padrao_texto = EntradaParametros._formatar_linha_matriz(linha_padrao)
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

            erro = EntradaParametros.validar_geometria(*(parametros + [matriz_secoes]))
            if erro:
                print("\n[AVISO] {}\nInforme os valores novamente.\n".format(erro))
                continue

            return tuple(parametros) + (matriz_secoes,)

    @staticmethod
    def obter_parametros_cae():
        from abaqus import getInputs

        padrao = CONSTANTES["PARAMETROS_PADRAO"]
        valores = [
            str(padrao[chave]) for chave, _, _, _ in EntradaParametros._CAMPOS_GEOMETRIA
        ]
        aviso = "Informe os parametros geometricos do bloco:"

        while True:
            campos = tuple(
                (rotulo_cae, valores[indice])
                for indice, (_, _, rotulo_cae, _) in enumerate(
                    EntradaParametros._CAMPOS_GEOMETRIA
                )
            )
            resultado = getInputs(
                fields=campos,
                label=aviso,
                dialogTitle="Parametros do Bloco Particionado",
            )
            if resultado is None:
                return None

            valores = list(resultado)
            try:
                parametros = [
                    (
                        int(resultado[indice])
                        if eh_int
                        else EntradaParametros._converter_float(resultado[indice])
                    )
                    for indice, (_, _, _, eh_int) in enumerate(
                        EntradaParametros._CAMPOS_GEOMETRIA
                    )
                ]
            except ValueError:
                aviso = "Erro de formato: digite apenas numeros validos."
                continue

            erro = EntradaParametros.validar_geometria(*parametros)
            if erro:
                aviso = "ERRO: " + erro
                continue
            break

        furos_na_linha = parametros[3]
        furos_na_coluna = parametros[4]
        matriz_padrao = EntradaParametros.gerar_matriz_padrao(
            furos_na_linha, furos_na_coluna
        )
        linhas_texto = [
            EntradaParametros._formatar_linha_matriz(linha) for linha in matriz_padrao
        ]
        aviso_matriz = (
            "Matriz de secoes (0 = frio, 1 = quente) - {} valores por linha:"
        ).format(furos_na_linha)

        while True:
            campos_matriz = tuple(
                (
                    "Linha {} (de cima para baixo):".format(indice + 1),
                    linhas_texto[indice],
                )
                for indice in range(furos_na_coluna)
            )
            resultado_matriz = getInputs(
                fields=campos_matriz,
                label=aviso_matriz,
                dialogTitle="Matriz de Secoes (0 = Frio, 1 = Quente)",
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
                aviso_matriz = "ERRO: " + str(erro_matriz)
                continue

            erro = EntradaParametros.validar_geometria(*(parametros + [matriz_secoes]))
            if erro:
                aviso_matriz = "ERRO: " + erro
                continue

            return tuple(parametros) + (matriz_secoes,)
