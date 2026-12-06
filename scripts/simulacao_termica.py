import math
import mesh
import os
from abaqus import mdb, session
from abaqusConstants import (
    ANALYSIS,
    CARTESIAN,
    COMPLETED,
    CONTOURS_ON_DEF,
    DC3D4,
    DC3D6,
    DC3D8,
    DCC3D8D,
    FINER,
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
    EXTENSOES_ARQUIVOS_JOB = (
        ".odb",
        ".inp",
        ".dat",
        ".msg",
        ".sta",
        ".com",
        ".prt",
        ".sim",
        ".log",
        ".lck",
        ".ipm",
        ".mdl",
        ".stt",
        ".abq",
        ".pac",
        ".sel",
        ".res",
    )

    def __init__(
        self,
        geometria,
        matriz_secoes,
        comprimento,
        nome_modelo,
        nome_job=None,
        abrir_visualizacao=False,
        limpar_mdb=False,
        limpar_arquivos_job=False,
        manter_odb=False,
    ):
        self.geometria = geometria
        self.matriz_secoes = matriz_secoes
        self.comprimento = comprimento
        self.nome_modelo = nome_modelo
        self.modelo = geometria["modelo"]
        self.peca = geometria["peca"]
        self.nome_job = nome_job
        self.abrir_visualizacao = abrir_visualizacao
        self.limpar_mdb = limpar_mdb
        self.limpar_arquivos_job = limpar_arquivos_job
        self.manter_odb = manter_odb
        self.resultados = None

    def executar(self):
        try:
            self.criar_materiais_e_secoes()
            self.atribuir_secoes()
            self.gerar_malha()
            self.configurar_transferencia_calor()
            self.executar_job()
            return self.peca
        except Exception:
            if self.limpar_mdb:
                self.limpar_recursos_mdb()
            raise

    def criar_materiais_e_secoes(self):
        materiais = CONSTANTES["MATERIAIS"]
        for nome in ("FluidoFrio", "FluidoQuente", "Solido"):
            dados = materiais[nome]
            mat = self.modelo.Material(name=nome)
            mat.Conductivity(table=((dados["condutividade"],),))
            mat.Density(table=((dados["densidade"],),))
            mat.SpecificHeat(table=((dados["calor_especifico"],),))
            self.modelo.HomogeneousSolidSection(
                name="Sec_{}".format(nome), material=nome, thickness=None
            )

    def atribuir_secoes(self):
        atribuicoes = [(self.peca.sets["Set_Matriz"], "Sec_Solido")]
        indice_tubo = 1
        for linha in self.matriz_secoes:
            for valor in linha:
                nome_secao = "Sec_FluidoFrio" if valor == 0 else "Sec_FluidoQuente"
                atribuicoes.append(
                    (self.peca.sets["Set_Tubo_{}".format(indice_tubo)], nome_secao)
                )
                indice_tubo += 1

        for regiao, nome_secao in atribuicoes:
            self.peca.SectionAssignment(
                region=regiao,
                sectionName=nome_secao,
                offset=0.0,
                offsetType=MIDDLE_SURFACE,
                offsetField="",
                thicknessAssignment=FROM_SECTION,
            )

    def _limpar_malha_e_sementes(self):
        try:
            self.peca.deleteMesh(regions=self.peca.cells)
        except Exception:
            pass
        try:
            self.peca.deleteSeeds(regions=self.peca.edges)
        except Exception:
            pass

    def _malha_valida_por_regiao(self):
        if len(self.peca.elements) == 0:
            return False
        if len(self.peca.sets["Set_Matriz"].elements) == 0:
            return False
        total_tubos = sum(len(linha) for linha in self.matriz_secoes)
        for indice_tubo in range(1, total_tubos + 1):
            nome_set = "Set_Tubo_{}".format(indice_tubo)
            if len(self.peca.sets[nome_set].elements) == 0:
                return False
        return True

    def gerar_malha(self):
        malha_config = CONSTANTES["MALHA"]
        raio_malha = self.geometria["raio_malha"]
        espaco_x = self.geometria["espaco_x"]
        espaco_y = self.geometria["espaco_y"]

        max_elementos_alvo = int(malha_config.get("max_elementos_alvo", 60000))
        max_elementos_absoluto = int(malha_config.get("max_elementos_absoluto", 120000))
        fator_refinamento_local_min = float(
            malha_config.get("fator_refinamento_local_min", 0.25)
        )
        max_tentativas = int(malha_config.get("max_tentativas_malha", 3))

        bbox = self.peca.cells.getBoundingBox()
        largura_x = max(1e-9, float(bbox["high"][0] - bbox["low"][0]))
        altura_y = max(1e-9, float(bbox["high"][1] - bbox["low"][1]))
        area_xy = largura_x * altura_y

        tamanho_global_base = min(
            raio_malha * malha_config["fator_raio"],
            self.comprimento / float(malha_config["fator_comprimento"]),
        )

        if (
            self.comprimento / float(tamanho_global_base)
            > malha_config["limite_elementos_comprimento"]
        ):
            n_z_efetivo = float(malha_config["numero_arestas_z"])
        else:
            n_z_efetivo = max(1.0, self.comprimento / float(tamanho_global_base))

        max_elementos_xy = max(1.0, float(max_elementos_alvo) / n_z_efetivo)
        tamanho_global = max(tamanho_global_base, math.sqrt(area_xy / max_elementos_xy))

        proporcao = malha_config["proporcao_extremos_z"]
        z_min = proporcao * self.comprimento
        z_max = (1.0 - proporcao) * self.comprimento

        def eh_aresta_z(aresta):
            return z_min < aresta.pointOn[0][2] < z_max

        celulas_matriz = self.peca.sets["Set_Matriz"].cells
        celulas_tubos = self.peca.sets["Set_Todos_Tubos"].cells
        arestas_z = tuple(aresta for aresta in self.peca.edges if eh_aresta_z(aresta))

        indices_arestas_tubos = set()
        for celula in celulas_tubos:
            indices_arestas_tubos.update(celula.getEdges())

        arestas_tubos_xy = tuple(
            self.peca.edges[idx]
            for idx in indices_arestas_tubos
            if not eh_aresta_z(self.peca.edges[idx])
        )

        tipos_matriz = (
            mesh.ElemType(elemCode=DC3D8, elemLibrary=STANDARD),
            mesh.ElemType(elemCode=DC3D6, elemLibrary=STANDARD),
            mesh.ElemType(elemCode=DC3D4, elemLibrary=STANDARD),
        )
        self.peca.setElementType(regions=(celulas_matriz,), elemTypes=tipos_matriz)
        self.peca.setElementType(
            regions=(celulas_tubos,),
            elemTypes=(mesh.ElemType(elemCode=DCC3D8D, elemLibrary=STANDARD),),
        )
        self.peca.setMeshControls(
            regions=celulas_matriz, elemShape=HEX_DOMINATED, technique=SWEEP
        )
        self.peca.setMeshControls(regions=celulas_tubos, elemShape=HEX, technique=SWEEP)

        tamanho_gap = min(
            espaco_x * malha_config["fator_espaco"],
            espaco_y * malha_config["fator_espaco"],
        )

        num_elementos = 0
        for tentativa in range(1, max(1, max_tentativas) + 1):
            if tentativa > 1:
                self._limpar_malha_e_sementes()

            self.peca.seedPart(
                size=tamanho_global,
                deviationFactor=malha_config["deviation_factor"],
                minSizeFactor=malha_config["min_size_factor"],
            )

            if (
                self.comprimento / float(tamanho_global)
                > malha_config["limite_elementos_comprimento"]
                and arestas_z
            ):
                self.peca.seedEdgeByNumber(
                    edges=arestas_z,
                    number=malha_config["numero_arestas_z"],
                    constraint=FIXED,
                )

            # Nas tentativas extras, relaxa ou remove o refinamento local agressivo nos tubos
            aplicar_refinamento_local = (
                tentativa < max_tentativas and tamanho_gap < tamanho_global
            )
            if aplicar_refinamento_local and arestas_tubos_xy:
                fator_local = min(
                    0.9, fator_refinamento_local_min * (1.5 ** (tentativa - 1))
                )
                tamanho_local = max(tamanho_gap, tamanho_global * fator_local)
                if tamanho_local < tamanho_global:
                    self.peca.seedEdgeBySize(
                        edges=arestas_tubos_xy,
                        size=tamanho_local,
                        deviationFactor=malha_config["deviation_factor"],
                        minSizeFactor=malha_config["min_size_factor"],
                        constraint=FINER,
                    )

            self.peca.generateMesh()
            num_elementos = len(self.peca.elements)
            malha_completa = self._malha_valida_por_regiao()
            dentro_limite = (
                max_elementos_absoluto <= 0 or num_elementos <= max_elementos_absoluto
            )

            if malha_completa and dentro_limite:
                return

            if tentativa < max_tentativas:
                if not dentro_limite and max_elementos_alvo > 0:
                    fator_escala = max(
                        1.25,
                        math.sqrt(float(num_elementos) / float(max_elementos_alvo))
                        * 1.15,
                    )
                    print(
                        "  Aviso: malha com {} elementos excedeu limite ({}). "
                        "Reajustando tamanho_global (x{:.2f})...".format(
                            num_elementos, max_elementos_absoluto, fator_escala
                        )
                    )
                    tamanho_global *= fator_escala
                else:
                    print(
                        "  Aviso: malha incompleta na tentativa {}. "
                        "Reajustando tamanho_global (x0.85)...".format(tentativa)
                    )
                    tamanho_global *= 0.85

        if not self._malha_valida_por_regiao():
            raise RuntimeError(
                "Falha ao gerar malha completa para a matriz e todos os tubos."
            )
        if max_elementos_absoluto > 0 and num_elementos > max_elementos_absoluto:
            raise RuntimeError(
                "Malha excedeu o limite maximo permitido ({} > {} elementos).".format(
                    num_elementos, max_elementos_absoluto
                )
            )

    def configurar_transferencia_calor(self):
        print("\nConfigurando transferencia de calor...")
        centros_x = self.geometria["centros_x"]
        centros_y = self.geometria["centros_y"]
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

        configs_bc = (
            (
                coordenadas_quentes,
                "Set_Faces_Quentes_Esq",
                "BC_Tubos_Quentes_Esq",
                "tubo_quente",
            ),
            (
                coordenadas_frias,
                "Set_Faces_Frias_Dir",
                "BC_Tubos_Frios_Dir",
                "tubo_frio",
            ),
        )

        for coordenadas, nome_set, _, _ in configs_bc:
            if coordenadas:
                faces = self.peca.faces.findAt(*coordenadas)
                self.peca.Set(faces=faces, name=nome_set)

        assembly = self.modelo.rootAssembly
        assembly.DatumCsysByDefault(CARTESIAN)
        instancia = assembly.Instance(
            name="Instancia_Bloco", part=self.peca, dependent=ON
        )
        self.modelo.HeatTransferStep(
            name="TransferenciaDeCalor", previous="Initial", response=STEADY_STATE
        )

        if "F-Output-1" in self.modelo.fieldOutputRequests:
            self.modelo.fieldOutputRequests["F-Output-1"].setValues(
                variables=("NT", "HFL", "RFL")
            )
        else:
            self.modelo.FieldOutputRequest(
                name="F-Output-1",
                createStepName="TransferenciaDeCalor",
                variables=("NT", "HFL", "RFL"),
            )

        for coordenadas, nome_set, nome_bc, chave_temp in configs_bc:
            if coordenadas:
                self.modelo.TemperatureBC(
                    name=nome_bc,
                    createStepName="TransferenciaDeCalor",
                    region=instancia.sets[nome_set],
                    fixed=OFF,
                    distributionType=UNIFORM,
                    fieldName="",
                    magnitude=CONSTANTES["TEMPERATURAS"][chave_temp],
                    amplitude=UNSET,
                )

        self._configurar_fluxo_massa(assembly, instancia)

    def _configurar_fluxo_massa(self, assembly, instancia):
        labels_nos = {0: set(), 1: set()}
        indice_tubo = 1
        for linha in self.matriz_secoes:
            for tipo_fluido in linha:
                conjunto_tubo = self.peca.sets["Set_Tubo_{}".format(indice_tubo)]
                for elemento in conjunto_tubo.elements:
                    labels_nos[tipo_fluido].update(
                        no.label for no in elemento.getNodes()
                    )
                indice_tubo += 1

        tipos_presentes = set(valor for linha in self.matriz_secoes for valor in linha)
        for tipo_fluido in tipos_presentes:
            if not labels_nos[tipo_fluido]:
                raise RuntimeError(
                    "Nenhum no de malha foi encontrado para os tubos do tipo {}.".format(
                        tipo_fluido
                    )
                )

        nomes_conjuntos = {0: "Set_Nos_Fluxo_Frio", 1: "Set_Nos_Fluxo_Quente"}
        for tipo_fluido in (0, 1):
            if labels_nos[tipo_fluido]:
                nos = instancia.nodes.sequenceFromLabels(
                    labels=tuple(sorted(labels_nos[tipo_fluido]))
                )
                assembly.Set(name=nomes_conjuntos[tipo_fluido], nodes=nos)

        materiais = CONSTANTES["MATERIAIS"]
        velocidades = CONSTANTES["VELOCIDADES"]
        fluxo_quente = (
            materiais["FluidoQuente"]["densidade"] * velocidades["FluidoQuente"]
        )
        fluxo_frio = materiais["FluidoFrio"]["densidade"] * velocidades["FluidoFrio"]
        dados_fluxo = ["*MASS FLOW RATE, OP=NEW"]
        if labels_nos[1]:
            dados_fluxo.append(
                "{}, 0.0, 0.0, {:.12g}".format(nomes_conjuntos[1], -fluxo_quente)
            )
        if labels_nos[0]:
            dados_fluxo.append(
                "{}, 0.0, 0.0, {:.12g}".format(nomes_conjuntos[0], fluxo_frio)
            )
        texto_fluxo = "\n".join(dados_fluxo) + "\n"

        keyword_block = self.modelo.keywordBlock
        keyword_block.synchVersions(storeNodesAndElements=False)
        blocos = keyword_block.sieBlocks

        indice_saida = None
        indices_fluxo = []
        for indice_bloco, bloco in enumerate(blocos):
            bloco_maiusculo = bloco.strip().upper()
            if bloco_maiusculo.startswith("*MASS FLOW RATE"):
                indices_fluxo.append(indice_bloco)
            if "OUTPUT REQUESTS" in bloco_maiusculo:
                indice_saida = indice_bloco

        if indice_saida is None or indice_saida == 0:
            raise RuntimeError(
                "Nao foi possivel localizar a secao OUTPUT REQUESTS para "
                "inserir *MASS FLOW RATE."
            )

        if len(indices_fluxo) == 1 and indices_fluxo[0] == indice_saida - 1:
            keyword_block.replace(indices_fluxo[0], texto_fluxo)
        else:
            for indice_bloco in reversed(indices_fluxo):
                keyword_block.replace(indice_bloco, "")
            keyword_block.insert(indice_saida - 1, texto_fluxo)

    def _resolver_nome_job(self, nome_job=None):
        return nome_job or self.nome_job or CONSTANTES["JOB"]["nome_padrao"]

    def _ler_texto_arquivo(self, caminho):
        if not os.path.exists(caminho):
            return ""
        try:
            with open(caminho, "rb") as arquivo:
                return arquivo.read().decode("latin-1", "ignore")
        except Exception:
            return ""

    def _job_concluido_por_sta(self, nome_job, caminho_odb):
        caminho_sta = nome_job + ".sta"
        if not os.path.exists(caminho_sta) or not os.path.exists(caminho_odb):
            return False
        if os.path.getsize(caminho_odb) <= 0:
            return False
        conteudo_sta = self._ler_texto_arquivo(caminho_sta).upper()
        return "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in conteudo_sta

    def _extrair_diagnostico_erro_job(self, nome_job):
        detalhes = []

        for extensao in (".msg", ".dat"):
            caminho = nome_job + extensao
            conteudo = self._ler_texto_arquivo(caminho)
            if not conteudo:
                continue
            linhas = [linha.strip() for linha in conteudo.splitlines()]
            for indice, linha in enumerate(linhas):
                if "***ERROR" in linha.upper():
                    bloco = [linha]
                    for proxima in linhas[indice + 1 : indice + 6]:
                        if not proxima or proxima.startswith("***"):
                            break
                        bloco.append(proxima)
                    detalhes.append("{} -> {}".format(caminho, " | ".join(bloco)))
                    break
            if detalhes:
                break

        if not detalhes:
            caminho_log = nome_job + ".log"
            conteudo_log = self._ler_texto_arquivo(caminho_log)
            if conteudo_log:
                linhas_log = [
                    linha.strip()
                    for linha in conteudo_log.splitlines()
                    if linha.strip()
                ]
                erros_log = [linha for linha in linhas_log if "ERROR" in linha.upper()]
                if erros_log:
                    detalhes.append(
                        "{} -> {}".format(caminho_log, " | ".join(erros_log[-3:]))
                    )
                elif linhas_log:
                    detalhes.append(
                        "{} (fim) -> {}".format(
                            caminho_log, " | ".join(linhas_log[-3:])
                        )
                    )

        if not detalhes:
            caminho_sta = nome_job + ".sta"
            conteudo_sta = self._ler_texto_arquivo(caminho_sta)
            if conteudo_sta:
                linhas_sta = [
                    linha.strip()
                    for linha in conteudo_sta.splitlines()
                    if linha.strip()
                ]
                if linhas_sta:
                    detalhes.append(
                        "{} (fim) -> {}".format(
                            caminho_sta, " | ".join(linhas_sta[-2:])
                        )
                    )

        if not detalhes:
            return "Nenhum arquivo de log (.msg/.dat/.log/.sta) encontrado em '{}'.".format(
                os.getcwd()
            )
        return " ; ".join(detalhes)

    def executar_job(self):
        nome_job = self._resolver_nome_job()
        caminho_odb = nome_job + ".odb"

        odb = None
        manter_odb_aberto = False
        sucesso = False
        try:
            self._fechar_odb_se_aberto(caminho_odb)
            # Remove arquivos residuais antigos para nao ler um .sta desatualizado
            self.limpar_arquivos_disco(nome_job=nome_job, manter_odb=False)

            print("\nSubmetendo e executando o job '{}'...".format(nome_job))
            job = mdb.Job(
                name=nome_job,
                model=self.nome_modelo,
                description="Analise de transferencia de calor",
                type=ANALYSIS,
                atTime=None,
                waitMinutes=0,
                waitHours=0,
                queue=None,
                memory=CONSTANTES["JOB"]["memoria_percentual"],
                memoryUnits=PERCENTAGE,
                getMemoryFromAnalysis=True,
                explicitPrecision=SINGLE,
                nodalOutputPrecision=SINGLE,
                echoPrint=OFF,
                modelPrint=OFF,
                contactPrint=OFF,
                historyPrint=OFF,
                userSubroutine="",
                scratch="",
                resultsFormat=ODB,
            )
            job.submit(consistencyChecking=OFF)
            job.waitForCompletion()

            status_job = getattr(job, "status", None)
            concluido_por_sta = self._job_concluido_por_sta(nome_job, caminho_odb)

            if status_job != COMPLETED and not concluido_por_sta:
                diagnostico = self._extrair_diagnostico_erro_job(nome_job)
                raise RuntimeError(
                    "Job '{}' nao foi concluido com sucesso "
                    "(status: {}, sta_ok: {}). Diagnostico: {}".format(
                        nome_job, status_job, concluido_por_sta, diagnostico
                    )
                )

            if status_job != COMPLETED and concluido_por_sta:
                print(
                    "Job '{}' concluido com sucesso (validado via .sta; "
                    "job.status={}).".format(nome_job, status_job)
                )
            else:
                print("Job '{}' finalizado com sucesso!".format(nome_job))

            if self.abrir_visualizacao:
                import visualization

                odb = session.openOdb(name=caminho_odb, readOnly=True)
                self.resultados = self.coletar_resultados(odb)
                viewport = session.viewports[session.currentViewportName]
                viewport.setValues(displayedObject=odb)
                viewport.odbDisplay.display.setValues(plotState=(CONTOURS_ON_DEF,))
                manter_odb_aberto = True
            else:
                from odbAccess import openOdb

                odb = openOdb(path=caminho_odb, readOnly=True)
                self.resultados = self.coletar_resultados(odb)

            sucesso = True
        finally:
            if odb is not None and not manter_odb_aberto:
                odb.close()

            if self.limpar_mdb:
                self.limpar_recursos_mdb(nome_job)

            if self.limpar_arquivos_job:
                if sucesso:
                    self.limpar_arquivos_disco(
                        nome_job=nome_job,
                        manter_odb=self.manter_odb or manter_odb_aberto,
                    )
                else:
                    print(
                        "Arquivos do job '{}' mantidos em '{}' para diagnostico.".format(
                            nome_job, os.getcwd()
                        )
                    )

    def limpar_arquivos_disco(self, nome_job=None, manter_odb=None):
        nome_job = self._resolver_nome_job(nome_job)
        preservar_odb = self.manter_odb if manter_odb is None else manter_odb

        if not preservar_odb:
            self._fechar_odb_se_aberto(nome_job + ".odb")

        for extensao in self.EXTENSOES_ARQUIVOS_JOB:
            if preservar_odb and extensao == ".odb":
                continue

            caminho_arquivo = nome_job + extensao
            if os.path.exists(caminho_arquivo):
                try:
                    os.remove(caminho_arquivo)
                except OSError as erro:
                    print(
                        "Aviso: nao foi possivel remover '{}': {}".format(
                            caminho_arquivo, erro
                        )
                    )

    def _fechar_odb_se_aberto(self, caminho_odb):
        odbs_abertos = getattr(session, "odbs", None)
        if not odbs_abertos:
            return
        caminho_abs = os.path.abspath(caminho_odb)
        for chave, odb_aberto in list(odbs_abertos.items()):
            if chave == caminho_odb or os.path.abspath(chave) == caminho_abs:
                odb_aberto.close()

    def limpar_recursos_mdb(self, nome_job=None):
        nome_job = self._resolver_nome_job(nome_job)
        if nome_job in mdb.jobs:
            del mdb.jobs[nome_job]

        if self.nome_modelo in mdb.models and len(mdb.models) > 1:
            del mdb.models[self.nome_modelo]
            self.modelo = None
            self.peca = None

    def _calcular_temp_media_saida_tubo(
        self,
        conjunto_tubo,
        nos_por_label,
        temperaturas_por_no,
        z_saida,
        tolerancia_z,
        nome_variavel_temperatura,
        rotulo_tipo,
        indice_tubo,
    ):
        labels_saida = set()
        soma_t_area = 0.0
        soma_area = 0.0

        for elemento in conjunto_tubo.elements:
            nos_face = []
            for no in elemento.getNodes():
                label = no.label
                if label not in nos_por_label:
                    raise RuntimeError(
                        "Nos da malha do tubo {} {} nao foram "
                        "encontrados na instancia do ODB.".format(
                            rotulo_tipo, indice_tubo
                        )
                    )
                if abs(nos_por_label[label].coordinates[2] - z_saida) <= tolerancia_z:
                    nos_face.append(label)
                    labels_saida.add(label)

            num_nos_face = len(nos_face)
            if num_nos_face < 3:
                continue

            pontos = []
            soma_t_face = 0.0
            for label in nos_face:
                if label not in temperaturas_por_no:
                    raise RuntimeError(
                        "A temperatura {} do no {} do tubo {} {} nao "
                        "esta disponivel no resultado.".format(
                            nome_variavel_temperatura,
                            label,
                            rotulo_tipo,
                            indice_tubo,
                        )
                    )
                coord = nos_por_label[label].coordinates
                pontos.append((float(coord[0]), float(coord[1])))
                soma_t_face += temperaturas_por_no[label]

            cx = sum(p[0] for p in pontos) / float(num_nos_face)
            cy = sum(p[1] for p in pontos) / float(num_nos_face)
            pontos.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx))

            area_face = 0.0
            for i in range(num_nos_face):
                x1, y1 = pontos[i]
                x2, y2 = pontos[(i + 1) % num_nos_face]
                area_face += x1 * y2 - x2 * y1
            area_face = 0.5 * abs(area_face)

            if area_face > 0.0:
                t_face = soma_t_face / float(num_nos_face)
                soma_t_area += t_face * area_face
                soma_area += area_face

        if not labels_saida:
            raise RuntimeError(
                "Nenhum no de saida em z={} foi encontrado para "
                "o tubo {} {}.".format(z_saida, rotulo_tipo, indice_tubo)
            )

        if soma_area > 0.0:
            temp_media_saida = soma_t_area / soma_area
        else:
            temperaturas_saida = []
            for label in labels_saida:
                if label not in temperaturas_por_no:
                    raise RuntimeError(
                        "A temperatura {} do no {} do tubo {} {} nao "
                        "esta disponivel no resultado.".format(
                            nome_variavel_temperatura,
                            label,
                            rotulo_tipo,
                            indice_tubo,
                        )
                    )
                temperaturas_saida.append(temperaturas_por_no[label])
            temp_media_saida = sum(temperaturas_saida) / float(len(temperaturas_saida))

        return temp_media_saida, len(labels_saida)

    def coletar_resultados(self, odb, log=False):
        nome_step = "TransferenciaDeCalor"
        if nome_step not in odb.steps:
            raise RuntimeError("O resultado nao contem a etapa '{}'.".format(nome_step))

        frames = odb.steps[nome_step].frames
        if not frames:
            raise RuntimeError(
                "Nenhum frame de resultado foi encontrado na etapa '{}'.".format(
                    nome_step
                )
            )

        frame = frames[-1]
        nome_variavel_temperatura = None
        for nome_variavel in ("NT11", "NT"):
            if nome_variavel in frame.fieldOutputs:
                nome_variavel_temperatura = nome_variavel
                break
        if nome_variavel_temperatura is None:
            raise RuntimeError(
                "A variavel de temperatura nodal nao foi encontrada. "
                "Variaveis disponiveis: {}.".format(
                    ", ".join(sorted(frame.fieldOutputs.keys()))
                )
            )

        nome_instancia = "INSTANCIA_BLOCO"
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

        valores_nt = (
            frame.fieldOutputs[nome_variavel_temperatura]
            .getSubset(region=instancia)
            .values
        )
        temperaturas_por_no = dict(
            (valor.nodeLabel, float(valor.data)) for valor in valores_nt
        )
        nos_por_label = dict((no.label, no) for no in instancia.nodes)

        materiais = CONSTANTES["MATERIAIS"]
        velocidades = CONSTANTES["VELOCIDADES"]
        temperaturas_entrada = CONSTANTES["TEMPERATURAS"]

        tolerancia_z = max(1e-5, abs(float(self.comprimento)) * 1e-5)

        resultados_tubos_quentes = []
        resultados_tubos_frios = []
        indice_tubo = 1

        for linha in self.matriz_secoes:
            for tipo_fluido in linha:
                eh_quente = tipo_fluido == 1
                rotulo_tipo = "quente" if eh_quente else "frio"
                chave_material = "FluidoQuente" if eh_quente else "FluidoFrio"
                z_saida = 0.0 if eh_quente else float(self.comprimento)
                temp_entrada = (
                    temperaturas_entrada["tubo_quente"]
                    if eh_quente
                    else temperaturas_entrada["tubo_frio"]
                )

                conjunto_tubo = self.peca.sets["Set_Tubo_{}".format(indice_tubo)]
                temp_media_saida, num_nos_saida = self._calcular_temp_media_saida_tubo(
                    conjunto_tubo=conjunto_tubo,
                    nos_por_label=nos_por_label,
                    temperaturas_por_no=temperaturas_por_no,
                    z_saida=z_saida,
                    tolerancia_z=tolerancia_z,
                    nome_variavel_temperatura=nome_variavel_temperatura,
                    rotulo_tipo=rotulo_tipo,
                    indice_tubo=indice_tubo,
                )

                volume_tubo = sum(
                    celula.getSize(printResults=False) for celula in conjunto_tubo.cells
                )
                area_secao = volume_tubo / float(self.comprimento)
                vazao_massica = (
                    materiais[chave_material]["densidade"]
                    * velocidades[chave_material]
                    * area_secao
                )
                delta_t = (
                    (temp_entrada - temp_media_saida)
                    if eh_quente
                    else (temp_media_saida - temp_entrada)
                )
                taxa_calor = (
                    vazao_massica
                    * materiais[chave_material]["calor_especifico"]
                    * delta_t
                )

                dados_tubo = {
                    "tubo": indice_tubo,
                    "tipo": rotulo_tipo,
                    "temperatura_media_saida": temp_media_saida,
                    "numero_nos": num_nos_saida,
                    "volume": volume_tubo,
                    "area_secao": area_secao,
                    "vazao_massica": vazao_massica,
                    "taxa_calor": taxa_calor,
                }
                if eh_quente:
                    resultados_tubos_quentes.append(dados_tubo)
                else:
                    resultados_tubos_frios.append(dados_tubo)

                indice_tubo += 1

        if not resultados_tubos_quentes and not resultados_tubos_frios:
            raise RuntimeError("Nenhum tubo foi encontrado para coletar resultados.")

        T_media_quente = (
            sum(r["temperatura_media_saida"] for r in resultados_tubos_quentes)
            / float(len(resultados_tubos_quentes))
            if resultados_tubos_quentes
            else None
        )
        T_media_frio = (
            sum(r["temperatura_media_saida"] for r in resultados_tubos_frios)
            / float(len(resultados_tubos_frios))
            if resultados_tubos_frios
            else None
        )

        Q_quente = sum(r["taxa_calor"] for r in resultados_tubos_quentes)
        Q_frio = sum(r["taxa_calor"] for r in resultados_tubos_frios)
        if resultados_tubos_quentes and resultados_tubos_frios:
            Q_medio = 0.5 * (Q_quente + Q_frio)
            denominador_q = max(abs(Q_quente), abs(Q_frio))
            erro_balanco_energia = (
                abs(Q_quente - Q_frio) / denominador_q if denominador_q > 0.0 else 0.0
            )
        elif resultados_tubos_quentes:
            Q_medio = Q_quente
            erro_balanco_energia = None
        else:
            Q_medio = Q_frio
            erro_balanco_energia = None

        volume_solido = sum(
            celula.getSize(printResults=False)
            for celula in self.peca.sets["Set_Matriz"].cells
        )
        massa_solido = volume_solido * materiais["Solido"]["densidade"]
        volume_tubos_quentes = sum(r["volume"] for r in resultados_tubos_quentes)
        volume_tubos_frios = sum(r["volume"] for r in resultados_tubos_frios)
        volume_total = volume_solido + volume_tubos_quentes + volume_tubos_frios
        fracao_solido = (
            volume_solido / float(volume_total) if volume_total > 0.0 else 0.0
        )

        num_elementos_solido = len(self.peca.sets["Set_Matriz"].elements)
        num_elementos_tubos = len(self.peca.sets["Set_Todos_Tubos"].elements)
        num_elementos_total = len(instancia.elements)
        num_nos_total = len(instancia.nodes)

        resultados = {
            "T_tubos": resultados_tubos_quentes,
            "T_media": T_media_quente,
            "T_tubos_quentes": resultados_tubos_quentes,
            "T_tubos_frios": resultados_tubos_frios,
            "T_media_quente": T_media_quente,
            "T_media_frio": T_media_frio,
            "Q_quente": Q_quente,
            "Q_frio": Q_frio,
            "Q_medio": Q_medio,
            "erro_balanco_energia": erro_balanco_energia,
            "volume_solido": volume_solido,
            "massa_solido": massa_solido,
            "volume_tubos_quentes": volume_tubos_quentes,
            "volume_tubos_frios": volume_tubos_frios,
            "volume_total": volume_total,
            "fracao_solido": fracao_solido,
            "num_elementos_total": num_elementos_total,
            "num_elementos_solido": num_elementos_solido,
            "num_elementos_tubos": num_elementos_tubos,
            "num_nos_total": num_nos_total,
        }

        if log:
            grupos_log = (
                (resultados_tubos_quentes, "quente", "z=0", T_media_quente),
                (
                    resultados_tubos_frios,
                    "frio",
                    "z={}".format(self.comprimento),
                    T_media_frio,
                ),
            )
            for lista_tubos, rotulo, pos_z, media in grupos_log:
                if lista_tubos:
                    print(
                        "\nTemperatura media de saida por tubo {} ({}):".format(
                            rotulo, pos_z
                        )
                    )
                    for r in lista_tubos:
                        print(
                            "  Tubo {}: T_sai={:.6f} | Q={:.6f}".format(
                                r["tubo"],
                                r["temperatura_media_saida"],
                                r["taxa_calor"],
                            )
                        )
                    print("Media {}: {:.6f}".format(rotulo, media))

            print(
                "\nQ_quente={:.6f} | Q_frio={:.6f} | Q_medio={:.6f}".format(
                    Q_quente, Q_frio, Q_medio
                )
            )
            if erro_balanco_energia is not None:
                print(
                    "Erro relativo do balanco de energia: {:.2f}%".format(
                        erro_balanco_energia * 100.0
                    )
                )
            print(
                "Solido: volume={:.6g}, massa={:.6g}, fracao={:.2f}%".format(
                    volume_solido, massa_solido, fracao_solido * 100.0
                )
            )
            print(
                "Malha: {} elementos ({} solido, {} tubos) | {} nos".format(
                    num_elementos_total,
                    num_elementos_solido,
                    num_elementos_tubos,
                    num_nos_total,
                )
            )
        return resultados
