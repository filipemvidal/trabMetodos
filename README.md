## Script de transferência de calor (Abaqus)

Execute `scripts/main.py` no Abaqus/CAE. Os módulos auxiliares devem
permanecer junto ao script:

- `constantes.py`: valores padrão e constantes do modelo.
- `entrada_parametros.py`: coleta e validação dos parâmetros.
- `geometria_bloco.py`: classe `ConstrutorGeometriaBloco`, responsável pela geometria.
- `simulacao_termica.py`: classe `SimulacaoTransferenciaCalor`, responsável por materiais,
  malha, condições térmicas e execução do job.

`main.py` coordena essas etapas pela função `executar_simulacao(...)`.

As velocidades dos fluidos são configuradas em `CONSTANTES['VELOCIDADES']`,
em m/s. O script calcula o fluxo mássico por área como densidade × velocidade
(kg/(m²·s)); o fluido quente escoa no sentido de Z negativo e o frio no sentido
de Z positivo. Mantenha as unidades de velocidade e densidade consistentes com
o sistema de unidades usado no modelo.

Após a execução do job, o script coleta a temperatura nodal `NT11` (solicitada
no modelo como `NT`) no último frame da etapa `TransferenciaDeCalor`. Para cada
tubo quente, calcula a média aritmética dos nós da saída em `z=0` e, em seguida,
a média simples entre as médias dos tubos. `coletar_resultados(odb)` retorna um
dicionário; passe `log=True` para exibir os valores no console.

Para repetir um mesmo caso e gravar os resultados em CSV:

```python
from entrada_parametros import EntradaParametros
from validacao import Validador

parametros = EntradaParametros.obter_parametros_terminal()
Validador(
    parametros,
    numero_execucoes=5,
    caminho_csv='temperaturas_validacao.csv'
).executar()
```

O CSV tem uma linha por tubo quente, uma coluna por execução e uma linha final
`Media_das_medias`. As execuções usam nomes próprios para modelo, peça, job e
ODB; o arquivo CSV é criado no diretório de trabalho do Abaqus.
