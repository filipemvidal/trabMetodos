## Script de transferência de calor (Abaqus)

Execute `scripts/main.py` no Abaqus/CAE. Os módulos auxiliares devem
permanecer junto ao script:

- `constantes.py`: valores padrão e constantes do modelo.
- `entrada_parametros.py`: coleta e validação dos parâmetros.
- `geometria_bloco.py`: classe `ConstrutorGeometriaBloco`, responsável pela geometria.
- `simulacao_termica.py`: classe `SimulacaoTransferenciaCalor`, responsável por materiais,
  malha, condições térmicas e execução do job.

`main.py` coordena essas etapas pela função `executar_simulacao(...)`.
