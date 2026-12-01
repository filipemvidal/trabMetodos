import mesh
from abaqus import mdb, session
from abaqusConstants import (
    ANALYSIS,
    CARTESIAN,
    CONTOURS_ON_DEF,
    DC3D4,
    DC3D6,
    DC3D8,
    DCC3D8D,
    FIXED,
    FROM_SECTION,
    HEX,
    HEX_DOMINATED,
    MIDDLE_SURFACE,
    OFF,
    ON,
    ODB,
    PERCENTAGE,
    SINGLE,
    STANDARD,
    STEADY_STATE,
    SWEEP,
    UNIFORM,
    UNSET,
)

from constantes import CONSTANTES


class SimulacaoTransferenciaCalor:
    def __init__(self, geometria, matriz_secoes, comprimento, nome_modelo, nome_job, abrir_visualizacao):
        self.geometria = geometria
        self.matriz_secoes = matriz_secoes
        self.comprimento = comprimento
        self.nome_modelo = nome_modelo
        self.modelo = geometria['modelo']
        self.peca = geometria['peca']
        self.nome_job = nome_job
        self.abrir_visualizacao = abrir_visualizacao
        self.resultados = None

    def executar(self):
        self.criar_materiais_e_secoes()
        self.atribuir_secoes()
        self.gerar_malha()
        self.configurar_transferencia_calor()
        self.executar_job()
        return self.peca

    def criar_materiais_e_secoes(self):
        materiais = CONSTANTES['MATERIAIS']
        mat_frio = self.modelo.Material(name='FluidoFrio')
        mat_frio.Conductivity(
            table=((materiais['FluidoFrio']['condutividade'],),)
        )
        mat_frio.Density(table=((materiais['FluidoFrio']['densidade'],),))
        mat_frio.SpecificHeat(
            table=((materiais['FluidoFrio']['calor_especifico'],),)
        )

        mat_quente = self.modelo.Material(name='FluidoQuente')
        mat_quente.Conductivity(
            table=((materiais['FluidoQuente']['condutividade'],),)
        )
        mat_quente.Density(table=((materiais['FluidoQuente']['densidade'],),))
        mat_quente.SpecificHeat(
            table=((materiais['FluidoQuente']['calor_especifico'],),)
        )

        mat_solido = self.modelo.Material(name='Solido')
        mat_solido.Conductivity(
            table=((materiais['Solido']['condutividade'],),)
        )
        mat_solido.Density(table=((materiais['Solido']['densidade'],),))
        mat_solido.SpecificHeat(
            table=((materiais['Solido']['calor_especifico'],),)
        )

        self.modelo.HomogeneousSolidSection(
            name='Sec_FluidoFrio',
            material='FluidoFrio',
            thickness=None
        )
        self.modelo.HomogeneousSolidSection(
            name='Sec_FluidoQuente',
            material='FluidoQuente',
            thickness=None
        )
        self.modelo.HomogeneousSolidSection(
            name='Sec_Solido',
            material='Solido',
            thickness=None
        )

    def atribuir_secoes(self):
        self.peca.SectionAssignment(
            region=self.peca.sets['Set_Matriz'],
            sectionName='Sec_Solido',
            offset=0.0,
            offsetType=MIDDLE_SURFACE,
            offsetField='',
            thicknessAssignment=FROM_SECTION
        )

        indice_tubo = 1
        for linha in self.matriz_secoes:
            for valor in linha:
                nome_secao = 'Sec_FluidoFrio' if valor == 0 else 'Sec_FluidoQuente'
                self.peca.SectionAssignment(
                    region=self.peca.sets['Set_Tubo_{}'.format(indice_tubo)],
                    sectionName=nome_secao,
                    offset=0.0,
                    offsetType=MIDDLE_SURFACE,
                    offsetField='',
                    thicknessAssignment=FROM_SECTION
                )
                indice_tubo += 1

    def gerar_malha(self):
        malha_config = CONSTANTES['MALHA']
        raio_malha = self.geometria['raio_malha']
        espaco_x = self.geometria['espaco_x']
        espaco_y = self.geometria['espaco_y']
        tamanho_malha = min(
            raio_malha * malha_config['fator_raio'],
            espaco_x * malha_config['fator_espaco'],
            espaco_y * malha_config['fator_espaco'],
            self.comprimento / malha_config['fator_comprimento']
        )
        self.peca.seedPart(
            size=tamanho_malha,
            deviationFactor=malha_config['deviation_factor'],
            minSizeFactor=malha_config['min_size_factor']
        )

        if (
            self.comprimento / tamanho_malha
            > malha_config['limite_elementos_comprimento']
        ):
            proporcao = malha_config['proporcao_extremos_z']
            arestas_z = [
                aresta for aresta in self.peca.edges
                if proporcao * self.comprimento < aresta.pointOn[0][2]
                < (1.0 - proporcao) * self.comprimento
            ]
            if arestas_z:
                self.peca.seedEdgeByNumber(
                    edges=arestas_z,
                    number=malha_config['numero_arestas_z'],
                    constraint=FIXED
                )

        celulas_matriz = self.peca.sets['Set_Matriz'].cells
        celulas_tubos = self.peca.sets['Set_Todos_Tubos'].cells
        tipos_matriz = (
            mesh.ElemType(elemCode=DC3D8, elemLibrary=STANDARD),
            mesh.ElemType(elemCode=DC3D6, elemLibrary=STANDARD),
            mesh.ElemType(elemCode=DC3D4, elemLibrary=STANDARD),
        )
        self.peca.setElementType(
            regions=(celulas_matriz,),
            elemTypes=tipos_matriz
        )
        self.peca.setElementType(
            regions=(celulas_tubos,),
            elemTypes=(mesh.ElemType(elemCode=DCC3D8D, elemLibrary=STANDARD),)
        )
        self.peca.setMeshControls(
            regions=celulas_matriz,
            elemShape=HEX_DOMINATED,
            technique=SWEEP
        )
        self.peca.setMeshControls(
            regions=celulas_tubos,
            elemShape=HEX,
            technique=SWEEP
        )
        self.peca.generateMesh()

    def configurar_transferencia_calor(self):
        print("\nConfigurando transferencia de calor...")
        centros_x = self.geometria['centros_x']
        centros_y = self.geometria['centros_y']
        coordenadas_quentes = []
        coordenadas_frias = []

        for indice_linha, centro_y in enumerate(reversed(centros_y)):
            for indice_coluna, centro_x in enumerate(centros_x):
                if self.matriz_secoes[indice_linha][indice_coluna] == 1:
                    coordenadas_quentes.append(
                        ((centro_x, centro_y, self.comprimento),)
                    )
                else:
                    coordenadas_frias.append(((centro_x, centro_y, 0.0),))

        if coordenadas_quentes:
            faces_quentes = self.peca.faces.findAt(*coordenadas_quentes)
            self.peca.Set(faces=faces_quentes, name='Set_Faces_Quentes_Esq')

        if coordenadas_frias:
            faces_frias = self.peca.faces.findAt(*coordenadas_frias)
            self.peca.Set(faces=faces_frias, name='Set_Faces_Frias_Dir')

        assembly = self.modelo.rootAssembly
        assembly.DatumCsysByDefault(CARTESIAN)
        instancia = assembly.Instance(
            name='Instancia_Bloco',
            part=self.peca,
            dependent=ON
        )
        self.modelo.HeatTransferStep(
            name='TransferenciaDeCalor',
            previous='Initial',
            response=STEADY_STATE
        )

        if 'F-Output-1' in self.modelo.fieldOutputRequests.keys():
            self.modelo.fieldOutputRequests['F-Output-1'].setValues(
                variables=('HFL', 'NT')
            )
        else:
            self.modelo.FieldOutputRequest(
                name='F-Output-1',
                createStepName='TransferenciaDeCalor',
                variables=('HFL', 'NT')
            )

        if coordenadas_quentes:
            self.modelo.TemperatureBC(
                name='BC_Tubos_Quentes_Esq',
                createStepName='TransferenciaDeCalor',
                region=instancia.sets['Set_Faces_Quentes_Esq'],
                fixed=OFF,
                distributionType=UNIFORM,
                fieldName='',
                magnitude=CONSTANTES['TEMPERATURAS']['tubo_quente'],
                amplitude=UNSET
            )

        if coordenadas_frias:
            self.modelo.TemperatureBC(
                name='BC_Tubos_Frios_Dir',
                createStepName='TransferenciaDeCalor',
                region=instancia.sets['Set_Faces_Frias_Dir'],
                fixed=OFF,
                distributionType=UNIFORM,
                fieldName='',
                magnitude=CONSTANTES['TEMPERATURAS']['tubo_frio'],
                amplitude=UNSET
            )

        self._configurar_fluxo_massa(assembly, instancia)

    def _configurar_fluxo_massa(self, assembly, instancia):
        labels_nos = {
            0: set(),
            1: set(),
        }
        indice_tubo = 1
        for linha in self.matriz_secoes:
            for tipo_fluido in linha:
                conjunto_tubo = self.peca.sets[
                    'Set_Tubo_{}'.format(indice_tubo)
                ]
                for elemento in conjunto_tubo.elements:
                    labels_nos[tipo_fluido].update(elemento.connectivity)
                indice_tubo += 1

        tipos_presentes = set(
            valor for linha in self.matriz_secoes for valor in linha
        )
        for tipo_fluido in tipos_presentes:
            if not labels_nos[tipo_fluido]:
                raise RuntimeError(
                    "Nenhum no de malha foi encontrado para os tubos do tipo {}.".format(
                        tipo_fluido
                    )
                )

        nomes_conjuntos = {
            0: 'Set_Nos_Fluxo_Frio',
            1: 'Set_Nos_Fluxo_Quente',
        }
        for tipo_fluido in (0, 1):
            if labels_nos[tipo_fluido]:
                nos = instancia.nodes.sequenceFromLabels(
                    labels=tuple(sorted(labels_nos[tipo_fluido]))
                )
                assembly.Set(
                    name=nomes_conjuntos[tipo_fluido],
                    nodes=nos
                )

        materiais = CONSTANTES['MATERIAIS']
        velocidades = CONSTANTES['VELOCIDADES']
        fluxo_quente = (
            materiais['FluidoQuente']['densidade']
            * velocidades['FluidoQuente']
        )
        fluxo_frio = (
            materiais['FluidoFrio']['densidade']
            * velocidades['FluidoFrio']
        )
        dados_fluxo = ['*MASS FLOW RATE, OP=NEW']
        if labels_nos[1]:
            dados_fluxo.append(
                '{}, 0.0, 0.0, {:.12g}'.format(
                    nomes_conjuntos[1], -fluxo_quente
                )
            )
        if labels_nos[0]:
            dados_fluxo.append(
                '{}, 0.0, 0.0, {:.12g}'.format(
                    nomes_conjuntos[0], fluxo_frio
                )
            )
        texto_fluxo = '\n'.join(dados_fluxo) + '\n'

        keyword_block = self.modelo.keywordBlock
        keyword_block.synchVersions(storeNodesAndElements=False)
        blocos = keyword_block.sieBlocks

        indice_saida = None
        indices_fluxo = []
        for indice_bloco, bloco in enumerate(blocos):
            bloco_maiusculo = bloco.strip().upper()
            if bloco_maiusculo.startswith('*MASS FLOW RATE'):
                indices_fluxo.append(indice_bloco)
            if 'OUTPUT REQUESTS' in bloco_maiusculo:
                indice_saida = indice_bloco

        if indice_saida is None or indice_saida == 0:
            raise RuntimeError(
                "Nao foi possivel localizar a secao OUTPUT REQUESTS para "
                "inserir *MASS FLOW RATE."
            )

        if (
            len(indices_fluxo) == 1
            and indices_fluxo[0] == indice_saida - 1
        ):
            keyword_block.replace(indices_fluxo[0], texto_fluxo)
        else:
            for indice_bloco in reversed(indices_fluxo):
                keyword_block.replace(indice_bloco, '')
            keyword_block.insert(indice_saida - 1, texto_fluxo)

    def executar_job(self):
        nome_job = CONSTANTES['JOB']['nome_padrao']
        print("\nSubmetendo e executando o job '{}'...".format(nome_job))
        mdb.Job(
            name=nome_job,
            model=self.nome_modelo,
            description='Analise de transferencia de calor',
            type=ANALYSIS,
            atTime=None,
            waitMinutes=0,
            waitHours=0,
            queue=None,
            memory=CONSTANTES['JOB']['memoria_percentual'],
            memoryUnits=PERCENTAGE,
            getMemoryFromAnalysis=True,
            explicitPrecision=SINGLE,
            nodalOutputPrecision=SINGLE,
            echoPrint=OFF,
            modelPrint=OFF,
            contactPrint=OFF,
            historyPrint=OFF,
            userSubroutine='',
            scratch='',
            resultsFormat=ODB
        )
        mdb.jobs[nome_job].submit(consistencyChecking=OFF)
        mdb.jobs[nome_job].waitForCompletion()
        print("Job '{}' finalizado com sucesso!".format(nome_job))

        import visualization
        odb = session.openOdb(name=nome_job + '.odb')
        self.resultados = self.coletar_resultados(odb)
        viewport = session.viewports[session.currentViewportName]
        viewport.setValues(displayedObject=odb)
        viewport.odbDisplay.display.setValues(
            plotState=(CONTOURS_ON_DEF,)
        )

    def coletar_resultados(self, odb, log=False):
        nome_step = 'TransferenciaDeCalor'
        if nome_step not in odb.steps:
            raise RuntimeError(
                "O resultado nao contem a etapa '{}'.".format(nome_step)
            )

        frames = odb.steps[nome_step].frames
        if not frames:
            raise RuntimeError(
                "Nenhum frame de resultado foi encontrado na etapa '{}'.".format(
                    nome_step
                )
            )

        frame = frames[-1]
        nome_variavel_temperatura = None
        for nome_variavel in ('NT11', 'NT'):
            if nome_variavel in frame.fieldOutputs:
                nome_variavel_temperatura = nome_variavel
                break
        if nome_variavel_temperatura is None:
            raise RuntimeError(
                "A variavel de temperatura nodal nao foi encontrada. "
                "Variaveis disponiveis: {}.".format(
                    ', '.join(sorted(frame.fieldOutputs.keys()))
                )
            )

        nome_instancia = 'INSTANCIA_BLOCO'
        instancia = None
        for instancia_candidata in odb.rootAssembly.instances.values():
            if instancia_candidata.name.upper() == nome_instancia:
                instancia = instancia_candidata
                break
        if instancia is None:
            raise RuntimeError(
                "A instancia '{}' nao foi encontrada no resultado.".format(
                    nome_instancia
                )
            )

        valores_nt = frame.fieldOutputs[nome_variavel_temperatura].getSubset(
            region=instancia
        ).values
        temperaturas_por_no = dict(
            (valor.nodeLabel, float(valor.data))
            for valor in valores_nt
        )
        nos_por_label = dict(
            (no.label, no) for no in instancia.nodes
        )
        tolerancia_z = max(1.0, abs(self.comprimento)) * 1e-8
        resultados_tubos = []
        indice_tubo = 1

        for linha in self.matriz_secoes:
            for tipo_fluido in linha:
                if tipo_fluido == 1:
                    conjunto_tubo = self.peca.sets[
                        'Set_Tubo_{}'.format(indice_tubo)
                    ]
                    labels_nos_tubo = set()
                    for elemento in conjunto_tubo.elements:
                        labels_nos_tubo.update(elemento.connectivity)

                    labels_sem_no = labels_nos_tubo.difference(nos_por_label)
                    if labels_sem_no:
                        raise RuntimeError(
                            "Nos da malha do tubo quente {} nao foram "
                            "encontrados na instancia do ODB.".format(
                                indice_tubo
                            )
                        )

                    labels_saida = [
                        label for label in labels_nos_tubo
                        if abs(nos_por_label[label].coordinates[2])
                        <= tolerancia_z
                    ]
                    if not labels_saida:
                        raise RuntimeError(
                            "Nenhum no de saida em z=0 foi encontrado para "
                            "o tubo quente {}.".format(indice_tubo)
                        )

                    temperaturas_saida = []
                    for label in labels_saida:
                        if label not in temperaturas_por_no:
                            raise RuntimeError(
                                "A temperatura {} do no {} do tubo {} nao "
                                "esta disponivel no resultado.".format(
                                    nome_variavel_temperatura, label,
                                    indice_tubo
                                )
                            )
                        temperaturas_saida.append(
                            temperaturas_por_no[label]
                        )

                    resultados_tubos.append({
                        'tubo': indice_tubo,
                        'temperatura_media_saida': (
                            sum(temperaturas_saida)
                            / float(len(temperaturas_saida))
                        ),
                        'numero_nos': len(temperaturas_saida),
                    })
                indice_tubo += 1

        if not resultados_tubos:
            raise RuntimeError(
                "Nenhum tubo quente foi encontrado para coletar resultados."
            )

        media_das_medias = (
            sum(
                resultado['temperatura_media_saida']
                for resultado in resultados_tubos
            )
            / float(len(resultados_tubos))
        )
        resultados = {
            'T_tubos': resultados_tubos,
            'T_media': media_das_medias,
        }

        if log:
            print("\nTemperatura media de saida por tubo quente:")
            for resultado in resultados_tubos:
                print(
                    "Tubo {}: {:.6f}".format(
                        resultado['tubo'],
                        resultado['temperatura_media_saida']
                    )
                )
            print("Media das medias: {:.6f}".format(media_das_medias))
        return resultados
