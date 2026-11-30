from abaqus import mdb
from abaqusConstants import (
    COPLANAR_EDGES,
    DEFORMABLE_BODY,
    FORWARD,
    SIDE1,
    THREE_D,
    TOP,
)

from constantes import CONSTANTES


class ConstrutorGeometriaBloco:
    def __init__(
        self,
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
    ):
        self.largura = largura
        self.altura = altura
        self.comprimento = comprimento
        self.furos_na_linha = furos_na_linha
        self.furos_na_coluna = furos_na_coluna
        self.diametro_tubo_frio = diametro_tubo_frio
        self.diametro_tubo_quente = diametro_tubo_quente
        self.matriz_secoes = matriz_secoes
        self.nome_modelo = nome_modelo
        self.nome_peca = nome_peca

    def criar(self):
        raio_tubo_frio = self.diametro_tubo_frio / 2.0
        raio_tubo_quente = self.diametro_tubo_quente / 2.0
        gap_minimo = CONSTANTES['GAP_MINIMO']

        larguras_colunas = []
        for indice_coluna in range(self.furos_na_linha):
            diametro_coluna = max(
                self.diametro_tubo_frio if self.matriz_secoes[indice_linha][indice_coluna] == 0
                else self.diametro_tubo_quente
                for indice_linha in range(self.furos_na_coluna)
            )
            larguras_colunas.append(diametro_coluna)

        alturas_linhas = []
        for linha in self.matriz_secoes:
            diametro_linha = max(
                self.diametro_tubo_frio if valor == 0 else self.diametro_tubo_quente
                for valor in linha
            )
            alturas_linhas.append(diametro_linha)

        largura_minima = sum(larguras_colunas) + gap_minimo * (self.furos_na_linha + 1)
        altura_minima = sum(alturas_linhas) + gap_minimo * (self.furos_na_coluna + 1)
        espaco_x = gap_minimo + (
            self.largura - largura_minima
        ) / float(self.furos_na_linha + 1)
        espaco_y = gap_minimo + (
            self.altura - altura_minima
        ) / float(self.furos_na_coluna + 1)

        centros_x = []
        posicao_x = espaco_x
        for largura_coluna in larguras_colunas:
            centros_x.append(posicao_x + largura_coluna / 2.0)
            posicao_x += largura_coluna + espaco_x

        centros_y = []
        posicao_y = espaco_y
        for altura_linha in reversed(alturas_linhas):
            centros_y.append(posicao_y + altura_linha / 2.0)
            posicao_y += altura_linha + espaco_y

        ponto_matriz = (espaco_x / 2.0, espaco_y / 2.0, self.comprimento / 2.0)
        raio_malha = max(self.diametro_tubo_frio, self.diametro_tubo_quente) / 2.0

        print("\nGerando geometria e particionando celulas...")
        if self.nome_modelo in mdb.models.keys():
            modelo = mdb.models[self.nome_modelo]
        else:
            modelo = mdb.Model(name=self.nome_modelo)

        sketch_base = modelo.ConstrainedSketch(
            name='__profile_base__',
            sheetSize=max(self.largura, self.altura)
            * CONSTANTES['MALHA']['fator_area_sketch']
        )
        sketch_base.rectangle(
            point1=(0.0, 0.0),
            point2=(self.largura, self.altura)
        )

        peca = modelo.Part(
            name=self.nome_peca,
            dimensionality=THREE_D,
            type=DEFORMABLE_BODY
        )
        peca.BaseSolidExtrude(sketch=sketch_base, depth=self.comprimento)
        del modelo.sketches['__profile_base__']

        face_frontal = peca.faces.findAt(
            ((self.largura / 2.0, self.altura / 2.0, self.comprimento),),
        )
        aresta_superior = peca.edges.findAt(
            ((self.largura / 2.0, self.altura, self.comprimento),),
        )
        transformacao = peca.MakeSketchTransform(
            sketchPlane=face_frontal[0],
            sketchUpEdge=aresta_superior[0],
            sketchPlaneSide=SIDE1,
            sketchOrientation=TOP,
            origin=(0.0, 0.0, self.comprimento)
        )

        sketch_particoes = modelo.ConstrainedSketch(
            name='__profile_part__',
            sheetSize=max(self.largura, self.altura)
            * CONSTANTES['MALHA']['fator_area_sketch'],
            transform=transformacao
        )
        peca.projectReferencesOntoSketch(
            sketch=sketch_particoes,
            filter=COPLANAR_EDGES
        )

        for indice_linha, centro_y in enumerate(reversed(centros_y)):
            for indice_coluna, centro_x in enumerate(centros_x):
                valor = self.matriz_secoes[indice_linha][indice_coluna]
                raio_tubo = raio_tubo_quente if valor == 1 else raio_tubo_frio
                sketch_particoes.CircleByCenterPerimeter(
                    center=(centro_x, centro_y),
                    point1=(centro_x + raio_tubo, centro_y)
                )

        peca.PartitionFaceBySketch(
            faces=face_frontal,
            sketch=sketch_particoes
        )
        del modelo.sketches['__profile_part__']

        eixo_extrude = peca.DatumAxisByTwoPoint(
            point1=(0.0, 0.0, self.comprimento),
            point2=(0.0, 0.0, 0.0)
        )
        for centro_y in reversed(centros_y):
            for centro_x in centros_x:
                celula_matriz = peca.cells.findAt((ponto_matriz,),)
                face_circulo = peca.faces.findAt(
                    ((centro_x, centro_y, self.comprimento),),
                )
                arestas_circulo = tuple(
                    peca.edges[indice] for indice in face_circulo[0].getEdges()
                )
                peca.PartitionCellByExtrudeEdge(
                    line=peca.datums[eixo_extrude.id],
                    cells=celula_matriz,
                    edges=arestas_circulo,
                    sense=FORWARD
                )

        celula_matriz = peca.cells.findAt((ponto_matriz,),)
        peca.Set(cells=celula_matriz, name='Set_Matriz')

        coordenadas_tubos = []
        indice_tubo = 1
        for centro_y in reversed(centros_y):
            for centro_x in centros_x:
                ponto_tubo = ((centro_x, centro_y, self.comprimento / 2.0),)
                coordenadas_tubos.append(ponto_tubo)
                celula_tubo = peca.cells.findAt(ponto_tubo,)
                peca.Set(cells=celula_tubo, name='Set_Tubo_{}'.format(indice_tubo))
                indice_tubo += 1

        todas_celulas_tubos = peca.cells.findAt(*coordenadas_tubos)
        peca.Set(cells=todas_celulas_tubos, name='Set_Todos_Tubos')

        return {
            'modelo': modelo,
            'peca': peca,
            'centros_x': centros_x,
            'centros_y': centros_y,
            'raio_malha': raio_malha,
            'espaco_x': espaco_x,
            'espaco_y': espaco_y,
        }
