CONSTANTES = {
    'PARAMETROS_PADRAO': {
        'largura': 1.0,
        'altura': 1.0,
        'comprimento': 10.0,
        'furos_na_linha': 3,
        'furos_na_coluna': 3,
        'diametro_tubo_frio': 0.2,
        'diametro_tubo_quente': 0.2,
    },
    'GAP_MINIMO': 0.01,
    'MATERIAIS': {
        'FluidoFrio': {
            'condutividade': 0.607,
            'densidade': 997.0,
            'calor_especifico': 4180.0,
        },
        'FluidoQuente': {
            'condutividade': 0.607,
            'densidade': 997.0,
            'calor_especifico': 4180.0,
        },
        'Solido': {
            'condutividade': 205.0,
            'densidade': 2700.0,
            'calor_especifico': 900.0,
        },
    },
    'TEMPERATURAS': {
        'tubo_quente': 100.0,
        'tubo_frio': 0.0,
    },
    'VELOCIDADES': {
        'FluidoQuente': 1.0,
        'FluidoFrio': 1.0,
    },
    'MALHA': {
        'fator_raio': 0.8,
        'fator_espaco': 0.9,
        'fator_comprimento': 10.0,
        'deviation_factor': 0.1,
        'min_size_factor': 0.1,
        'numero_arestas_z': 25,
        'proporcao_extremos_z': 0.01,
        'limite_elementos_comprimento': 25.0,
        'fator_area_sketch': 4.0,
    },
    'JOB': {
        'memoria_percentual': 90,
        'nome_padrao': 'Job_TransferenciaDeCalor',
    },
}
