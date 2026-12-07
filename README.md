# Otimização Termo-Geométrica de Trocador de Calor (Abaqus + Python)

Framework automatizado em Python integrado ao **Abaqus/CAE** para modelagem paramétrica, simulação de transferência de calor conjugada em regime permanente, estudo paramétrico, validação de reprodutibilidade e otimização geométrica de um trocador de calor de blocos com múltiplos tubos em contracorrente.

---

## 1. Estrutura do Projeto

Os módulos principais residem na pasta `scripts/` e devem permanecer juntos no mesmo diretório para que as importações funcionem corretamente dentro do interpretador do Abaqus:

| Arquivo | Responsabilidade |
| :--- | :--- |
| `scripts/main.py` | Ponto de entrada principal. Coordena todo o fluxo pela função `executar_simulacao(...)` e gerencia os modos de execução (`unico`, `parametrico`, `otimizacao` e `validacao`). |
| `scripts/constantes.py` | Centraliza o dicionário `CONSTANTES`: dimensões padrão, propriedades termofísicas dos materiais, temperaturas de entrada, velocidades, parâmetros de malha, grades do estudo paramétrico e limites da otimização. |
| `scripts/entrada_parametros.py` | Classe `EntradaParametros`: coleta interativa via terminal ou interface CAE (`getInputs`), geração da matriz de seções alternadas (frio/quente) e validação das restrições geométricas e de espaçamento mínimo (`GAP_MINIMO`). |
| `scripts/geometria_bloco.py` | Classe `ConstrutorGeometriaBloco`: cria o sólido 3D no Abaqus, projeta os perfis circulares e particiona as células da matriz sólida e dos tubos, criando os respectivos *sets*. |
| `scripts/simulacao_termica.py` | Classe `SimulacaoTransferenciaCalor`: atribui materiais/seções, gera a malha adaptativa (`DC3D8`/`DC3D6`/`DC3D4` no sólido e `DCC3D8D` nos tubos), aplica condições de contorno, injeta `*MASS FLOW RATE` via `keywordBlock`, submete o job e extrai os resultados do `.odb`. |
| `scripts/estudo_parametrico.py` | Classe `EstudoParametrico`: automatiza varreduras paramétricas (`univariado` ou `fatorial`) com cache de configurações repetidas, exportação para `.csv`/`.json` e análise de sensibilidade. |
| `scripts/otimizacao.py` | Classe `OtimizadorTrocadorCalor`: executa a otimização misto-inteira híbrida (**LHS Viável + Pattern Search / Hooke-Jeeves**) com reparo automático de geometrias inviáveis. |
| `scripts/validacao.py` | Classe `Validador`: executa múltiplas réplicas de uma mesma configuração geométrica para verificar reprodutibilidade numérica e exportar os resultados em `.csv`. |
| `scripts/imprime.py` | Pós-processamento externo: lê o CSV gerado pelo estudo paramétrico, imprime a tabela comparativa no terminal e gera gráficos de `watts/metro` por índice de caso e por variável. |
| `requirements.txt` / `setup.py` / `setup.ps1` | Configuração do ambiente virtual local (`.venv`) e instalação de dependências externas (`matplotlib`, `numpy`) fora do Abaqus. |

---

## 2. Modelagem Física e Pós-Processamento no Abaqus

### Escoamento e Transferência de Calor

* **Regime e Tipo de Análise:** Transferência de calor em regime permanente (`STEADY_STATE`) utilizando elementos convectivos/difusivos `DCC3D8D` nos canais de fluido e elementos difusivos `DC3D8`/`DC3D6`/`DC3D4` na matriz sólida.
* **Fluxo Mássico em Contracorrente:** As velocidades dos fluidos são configuradas em `CONSTANTES['VELOCIDADES']` (em m/s). O script calcula o fluxo mássico por unidade de área como:

$$
\dot{m}'' = \rho \cdot v \quad [\text{kg}/(\text{m}^2\cdot\text{s})]
$$

  * **Fluido Quente (`1`):** entra em $z = \text{comprimento}$ (`tubo_quente`) e escoa no sentido negativo de $Z$ ($-\dot{m}''$), saindo em $z = 0$.
  * **Fluido Frio (`0`):** entra em $z = 0$ (`tubo_frio`) e escoa no sentido positivo de $Z$ ($+\dot{m}''$), saindo em $z = \text{comprimento}$.
  * *Nota:* Mantenha as unidades de densidade, velocidade, condutividade e dimensões sempre consistentes (SI) em `constantes.py`.

### Extração de Resultados (`.odb`)

Após a conclusão do job, o método `coletar_resultados(odb)` lê a variável nodal `NT11` (solicitada no step `TransferenciaDeCalor` como `NT`) no último *frame*:

1. Para cada tubo, calcula a temperatura média na seção de saída ($z = 0$ para tubos quentes e $z = \text{comprimento}$ para tubos frios) ponderada pela área das faces dos elementos na saída.
2. Calcula a taxa de transferência de calor por tubo ($\dot{Q} = \dot{m} \, c_p \, \Delta T$), os totais $Q_{\text{quente}}$ e $Q_{\text{frio}}$, a média $Q_{\text{médio}} = \frac{1}{2}(Q_{\text{quente}} + Q_{\text{frio}})$ e o erro relativo do balanço de energia.
3. Retorna um dicionário completo com todas as métricas térmicas, geométricas e de malha. Passe `log=True` em `coletar_resultados(odb, log=True)` para exibir o detalhamento no console.

---

## 3. Formulação Matemática da Otimização

### Função Objetivo (Maximização em W/m)

O problema de otimização busca maximizar a taxa de transferência de calor por unidade de comprimento axial do trocador de calor, medida em Watts por metro (W/m):

$$
\max_{\mathbf{x}} \; f(\mathbf{x}) = \frac{Q_{\text{médio}}(\mathbf{x})}{\text{comprimento}} \quad [\text{W/m}]
$$

Onde:

* $Q_{\text{médio}}$: média entre o calor cedido pelos tubos quentes ($Q_{\text{quente}}$) e o calor absorvido pelos tubos frios ($Q_{\text{frio}}$), em Watts (W).
* $\text{comprimento}$: extensão axial do trocador de calor ao longo do eixo $Z$, em metros (m).

**Por que normalizar em W/m?**

* Evita que o otimizador simplesmente empurre a variável `comprimento` para o limite superior apenas para acumular maior área de troca e calor total absoluto.
* Avalia diretamente a **eficiência térmica linear** do trocador (quanto calor é transferido por metro de comprimento construído).

### Variáveis de Projeto e Restrições

O vetor de projeto misto-inteiro $\mathbf{x}$ contempla 7 variáveis configuradas em `CONSTANTES['OTIMIZACAO']['variaveis']`:

* **Contínuas (`float`):** `largura` ($X$), `altura` ($Y$), `comprimento` ($Z$), `diametro_tubo_frio` ($d_f$) e `diametro_tubo_quente` ($d_q$).
* **Discretas (`int`):** `furos_na_linha` ($n_x$) e `furos_na_coluna` ($n_y$).
* **Restrições Geométricas:** todas as dimensões devem respeitar os limites inferiores/superiores, garantir espaçamento mínimo entre tubos e bordas (`GAP_MINIMO`) e manter pelo menos um tubo frio e um tubo quente na grade ($n_x \cdot n_y \ge 2$).

---

## 4. Estratégias de Estudo Paramétrico e Otimização

### 4.1. Modo Univariado (*One-at-a-Time* / OFAT)

* **Funcionamento:** Parte-se da configuração base (`PARAMETROS_PADRAO`). Apenas **uma** variável geométrica é alterada por vez, enquanto todas as demais permanecem congeladas nos valores padrão.
* **Custo Computacional:** Crescimento linear com o número de níveis extras:

$$
N_{\text{sim}} = 1 + \sum_{i=1}^{k} (n_i - 1)
$$

  *Exemplo:* Para 7 variáveis com 3 valores cada (1 base + 2 variações por variavel), realizam-se $1 + 7 \times 2 = 15$ simulações.

* **Vantagens:** Baixo custo no Abaqus; fácil interpretação do efeito isolado de cada parâmetro; ideal para análise de sensibilidade inicial.
* **Limitações:** Não captura interações entre variáveis (ex.: aumentar $n_x$ pode exigir aumentar a `largura` ou reduzir os diâmetros simultaneamente) e raramente encontra o ótimo global.

### 4.2. Modo Fatorial Completo (*Full Factorial*)

* **Funcionamento:** Testa **todas** as combinações possíveis entre os valores definidos para cada variável (produto cartesiano dos conjuntos), descartando antes da simulação apenas as combinações geometricamente inviáveis.
* **Custo Computacional:** Crescimento exponencial (produto do número de níveis de cada variável):

$$
N_{\text{sim}} = \prod_{i=1}^{k} n_i
$$

  *Exemplo:* Para 2 variáveis com 3 níveis cada, são $3 \times 3 = 9$ simulações; para 7 variáveis com 3 níveis cada, são $3^7 = 2.187$ combinações.

* **Vantagens:** Mapeia exaustivamente a grade discreta definida; captura 100% das interações entre parâmetros; garante o ótimo dentro da grade testada.
* **Limitações:** Explosão combinatória com muitas variáveis/níveis e restrição aos pontos discretos pré-definidos.

### 4.3. Relação com a Otimização Automática (LHS + Pattern Search)

* O **modo Univariado** identifica rapidamente quais parâmetros governam a sensibilidade térmica.
* O **modo Fatorial** mapeia interações quando o espaço discreto é pequeno.
* A **Otimização Automática** (`OtimizadorTrocadorCalor`) combina amostragem global via **Latin Hypercube Sampling (LHS) Viável** com refinamento local via **Pattern Search (Hooke-Jeeves) Misto-Inteiro** e reparo automático de restrições, explorando o espaço contínuo/inteiro viável sem exigir milhares de avaliações.

---

## 5. Como Executar

### 5.1. Simulação e Otimização no Abaqus/CAE

Execute `scripts/main.py` diretamente pelo Abaqus/CAE (*File* -> *Run Script...*) ou via linha de comando do Abaqus, definindo `MODO_EXECUCAO` em `main.py` (`'unico'`, `'parametrico'`, `'otimizacao'` ou `'validacao'`) ou passando o argumento:

```bash
abaqus cae noGUI=scripts/main.py -- parametrico
abaqus cae noGUI=scripts/main.py -- otimizacao
```

### 5.2. Validação de Reprodutibilidade

Para repetir um mesmo caso $N$ vezes e salvar as temperaturas de saída e a média geral em CSV no diretório de trabalho do Abaqus:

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

O arquivo gerado contém uma linha por tubo quente, uma coluna por execução e uma linha final `Media_das_medias`, utilizando identificadores exclusivos de modelo, peça, job e `.odb` a cada réplica.

### 5.3. Configuração do Ambiente Python Externo e Geração de Gráficos

Para gerar os gráficos a partir dos CSVs fora do Abaqus, configure o ambiente virtual local `.venv` e execute `imprime.py`:

```powershell
# 1. Criar .venv e instalar matplotlib/numpy
py setup.py

# 2. Gerar tabela no terminal e graficos em PNG a partir do CSV
.\.venv\Scripts\python.exe scripts\imprime.py
```

Os resultados são salvos em `resultados_parametrico/` (`estudo_parametrico_resultados.csv`, `watts_por_metro_por_caso.png` e `watts_por_metro_por_variavel.png`) e em `resultados_otimizacao/` (`otimizacao_historico.csv`, `otimizacao_comparacao.csv` e `otimizacao_resumo.json`).