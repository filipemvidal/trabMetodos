# -*- coding: mbcs -*-
#
# Abaqus/CAE Release 6.14-5 replay file
# Internal Version: 2015_08_18-11.37.49 135153
# Run by Usuario on Sun Dec 06 16:32:05 2026
#

# from driverUtils import executeOnCaeGraphicsStartup
# executeOnCaeGraphicsStartup()
#: Executing "onCaeGraphicsStartup()" in the site directory ...
from abaqus import *
from abaqusConstants import *
session.Viewport(name='Viewport: 1', origin=(1.11979, 1.12269), width=164.833, 
    height=111.37)
session.viewports['Viewport: 1'].makeCurrent()
from driverUtils import executeOnCaeStartup
executeOnCaeStartup()
execfile('main.py', __main__.__dict__)
#: 
#: Modo de execucao selecionado: 'parametrico'
#: 
#: ==============================================================================
#: INICIANDO ESTUDO PARAMETRICO | Estrategia: univariado | Casos: 22
#: ==============================================================================
#: 
#: [Parametrico 1/22] Executando base=base (job: JobPar_001)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_001" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_001'...
#: Job 'JobPar_001' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_001.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (13.4s) | watts/metro=540099.45 W/m | Q_medio=1080198.89 W | massa=3873.19 kg | T_q=97.93 | T_f=1.65
#: 
#: [Parametrico 2/22] Executando largura=0.8 (job: JobPar_002)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_002" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_002'...
#: Job 'JobPar_002' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_002.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (22.7s) | watts/metro=491498.32 W/m | Q_medio=982996.63 W | massa=2793.19 kg | T_q=98.12 | T_f=1.50
#: [Parametrico 3/22] largura=1.0 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 4/22] Executando largura=1.2 (job: JobPar_003)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_003" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_003'...
#: Job 'JobPar_003' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_003.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (13.3s) | watts/metro=490201.41 W/m | Q_medio=980402.82 W | massa=4953.19 kg | T_q=98.12 | T_f=1.50
#: 
#: [Parametrico 5/22] Executando altura=0.8 (job: JobPar_004)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_004" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_004'...
#: Job 'JobPar_004' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_004.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (22.7s) | watts/metro=488933.89 W/m | Q_medio=977867.77 W | massa=2793.19 kg | T_q=98.13 | T_f=1.49
#: [Parametrico 6/22] altura=1.0 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 7/22] Executando altura=1.2 (job: JobPar_005)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_005" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_005'...
#: Job 'JobPar_005' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_005.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       14
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (13.3s) | watts/metro=486968.96 W/m | Q_medio=973937.91 W | massa=4953.19 kg | T_q=98.14 | T_f=1.49
#: 
#: [Parametrico 8/22] Executando comprimento=1.5 (job: JobPar_006)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_006" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_006'...
#: Job 'JobPar_006' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_006.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (11.1s) | watts/metro=541420.82 W/m | Q_medio=812131.24 W | massa=2904.89 kg | T_q=98.45 | T_f=1.24
#: [Parametrico 9/22] comprimento=2.0 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 10/22] Executando comprimento=2.5 (job: JobPar_007)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_007" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_007'...
#: Job 'JobPar_007' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_007.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (11.4s) | watts/metro=535361.09 W/m | Q_medio=1338402.73 W | massa=4841.48 kg | T_q=97.44 | T_f=2.04
#: 
#: [Parametrico 11/22] Executando furos_na_linha=2 (job: JobPar_008)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_008" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_008'...
#: Job 'JobPar_008' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_008.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       11
#: Number of Node Sets:          13
#: Number of Steps:              1
#:   -> OK (13.2s) | watts/metro=292446.56 W/m | Q_medio=584893.12 W | massa=4382.12 kg | T_q=98.51 | T_f=1.49
#: [Parametrico 12/22] furos_na_linha=3 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 13/22] Executando furos_na_linha=4 (job: JobPar_009)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_009" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_009'...
#: Job 'JobPar_009' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_009.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       17
#: Number of Node Sets:          19
#: Number of Steps:              1
#:   -> OK (80.1s) | watts/metro=757033.02 W/m | Q_medio=1514066.03 W | massa=3364.25 kg | T_q=98.07 | T_f=1.93
#: 
#: [Parametrico 14/22] Executando furos_na_coluna=2 (job: JobPar_010)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_010" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_010'...
#: Job 'JobPar_010' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_010.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       11
#: Number of Node Sets:          13
#: Number of Steps:              1
#:   -> OK (15.8s) | watts/metro=293436.50 W/m | Q_medio=586873.01 W | massa=4382.12 kg | T_q=98.51 | T_f=1.50
#: [Parametrico 15/22] furos_na_coluna=3 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 16/22] Executando furos_na_coluna=4 (job: JobPar_011)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_011" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_011'...
#: Job 'JobPar_011' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_011.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       18
#: Number of Node Sets:          19
#: Number of Steps:              1
#:   -> OK (67.6s) | watts/metro=757328.04 W/m | Q_medio=1514656.09 W | massa=3364.25 kg | T_q=98.07 | T_f=1.93
#: 
#: [Parametrico 17/22] Executando diametro_tubo_frio=0.15 (job: JobPar_012)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_012" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_012'...
#: Job 'JobPar_012' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_012.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (17.8s) | watts/metro=439754.71 W/m | Q_medio=879509.43 W | massa=4244.29 kg | T_q=98.32 | T_f=2.39
#: [Parametrico 18/22] diametro_tubo_frio=0.2 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 19/22] Executando diametro_tubo_frio=0.25 (job: JobPar_013)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_013" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_013'...
#: Job 'JobPar_013' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_013.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (23.2s) | watts/metro=447015.20 W/m | Q_medio=894030.41 W | massa=3396.06 kg | T_q=98.29 | T_f=0.87
#: 
#: [Parametrico 20/22] Executando diametro_tubo_quente=0.15 (job: JobPar_014)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_014" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_014'...
#: Job 'JobPar_014' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_014.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       15
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (13.4s) | watts/metro=432177.16 W/m | Q_medio=864354.31 W | massa=4170.07 kg | T_q=97.06 | T_f=1.32
#: [Parametrico 21/22] diametro_tubo_quente=0.2 -> reutilizado do cache (status: ok)
#: 
#: [Parametrico 22/22] Executando diametro_tubo_quente=0.25 (job: JobPar_015)...
#: 
#: Gerando geometria e particionando celulas...
#: The model "ModPar_015" has been created.
#: 
#: Configurando transferencia de calor...
#: Warning: History output is not requested in the following steps:
#: TransferenciaDeCalor
#: 
#: Submetendo e executando o job 'JobPar_015'...
#: Job 'JobPar_015' concluido com sucesso (validado via .sta; job.status=None).
#: Model: C:/Users/Usuario/Documents/GitHub/trabMetodos/scripts/JobPar_015.odb
#: Number of Assemblies:         1
#: Number of Assembly instances: 0
#: Number of Part instances:     1
#: Number of Meshes:             1
#: Number of Element Sets:       14
#: Number of Node Sets:          16
#: Number of Steps:              1
#:   -> OK (16.4s) | watts/metro=448699.40 W/m | Q_medio=897398.80 W | massa=3491.48 kg | T_q=98.90 | T_f=1.37
#: 
#: Aviso: nao foi possivel gerar graficos automaticamente (invalid syntax (imprime.py, line 690)). Execute 'python imprime.py resultados_parametrico\estudo_parametrico_resultados.csv' externamente.
#: 
#: ==============================================================================
#: RESUMO DO ESTUDO PARAMETRICO (UNIVARIADO)
#: ==============================================================================
#: Casos planejados: 22 | Validos: 22 | Invalidos: 0 | Erros: 0 | Simulacoes executadas: 15 | Tempo total: 355.6s
#: 
#: Parametro                     Amp W/m  Amp W/m (%)    Amp Q_medio    Amp Q (%)
#: ------------------------------------------------------------------------------
#: furos_na_linha              464586.46       86.02%      929172.91       86.02%
#: furos_na_coluna             463891.54       85.89%      927783.08       85.89%
#: diametro_tubo_quente        107922.29       19.98%      215844.58       19.98%
#: diametro_tubo_frio          100344.73       18.58%      200689.46       18.58%
#: altura                       53130.49        9.84%      106260.98        9.84%
#: largura                      49898.03        9.24%       99796.07        9.24%
#: comprimento                   6059.73        1.12%      526271.49       48.72%
#: 
#: Arquivos salvos:
#:   - CSV:  C:\Users\Usuario\Documents\GitHub\trabMetodos\scripts\resultados_parametrico\estudo_parametrico_resultados.csv
#:   - JSON: C:\Users\Usuario\Documents\GitHub\trabMetodos\scripts\resultados_parametrico\estudo_parametrico_resumo.json
#: ==============================================================================
print 'RT script done'
#: RT script done
