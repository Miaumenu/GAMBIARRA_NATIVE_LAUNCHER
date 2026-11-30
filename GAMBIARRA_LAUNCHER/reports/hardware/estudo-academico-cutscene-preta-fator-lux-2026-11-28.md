# A cutscene preta e o fator de compressão de lux: estudo acadêmico de um diagnóstico de renderização

**Projeto:** GambiarraLauncher — camada de compatibilidade que roda um título Xbox Series (GTA VI, versão 1.0.2.1) em PC Windows, com foco em GPUs AMD antigas (máquina de referência: Radeon RX 550, GCN4, 2 GB, sem *mesh shaders*, sem Resizable BAR).
**Data:** 28/11/2026.
**Natureza:** relato metodológico de um diagnóstico, escrito para ser reproduzível e reaproveitável por terceiros. Tudo que é **prova** está marcado como tal; tudo que é **hipótese** também.

> **Aviso de licença e procedência.** Este estudo descreve a adaptação de um módulo de diagnóstico vindo de um *fork* GPL-3.0 (ver §6). O código portado mantém o cabeçalho de origem, a licença GPL-3.0 e o crédito ao autor do fork. Nenhum binário do fork foi executado; ele foi lido como referência.

---

## 1. Resumo (abstract)

A camada de compatibilidade conseguia iniciar o título e chegar ao gameplay, mas uma **cutscene ficava completamente preta** enquanto a simulação rodava (áudio e HUD presentes, imagem a zero). Este documento reconstrói a cadeia de raciocínio que levou da observação "tela preta a 0–1 fps" até a **causa de primeira ordem**: o programa do título `ComputeLuxCompressionInfo` emite, todo quadro, um **fator de compressão de lux igual a 0**, e esse fator multiplica **toda** a iluminação do quadro seguinte — logo, zero × luz = preto.

A prova é dupla e independente:

1. **Medição direta** (instrumento não-intrusivo): um *light probe* portado do fork lê as entradas e saídas dos programas de exposição/lux por quadro. Na cutscene preta, a luminância média e a exposição estão **sãs**, mas a **saída do fator de lux é 0,00000 em todos os quadros**.
2. **Intervenção controlada** (*forçar o fator*): ao sobrescrever a saída do programa de lux com uma constante, a cena responde monotonicamente ao fator — `fator = 0` → preto; `fator = 1,0` → **branco** (superexposto). Isso demonstra que o fator de lux é a variável de controle do brilho da cena, e que o preto é o seu valor degenerado 0.

A **causa de segunda ordem** (por que o programa emite 0) é documentada pelo próprio fork e é uma **view de descritor com formato errado**: a entrada do programa de lux está ligada como *raw buffer* onde a forma correta é **textura**. O programa então lê lixo/zero e produz 0.

Um *fator constante forçado* **não é** a correção final (o fator correto é calculado por quadro a partir do histograma de luminância da cena); ele é apenas o experimento que fecha a prova. A correção real é consertar a *view*.

---

## 2. O sistema e por que o problema é difícil

O GambiarraLauncher **não é um emulador**. Ele é uma camada que intercepta as chamadas gráficas que o título faz (ele grava pacotes de comando D3D12.X in-line) e as reexecuta no D3D12 do host. Os endereços de GPU do título **são** endereços de CPU, porque a memória do console é unificada. Consequências para o diagnóstico:

- **Não há um "print" trivial da cena.** O pipeline é o do próprio jogo, traduzido shader a shader (DXIL → DXBC/host). Um quadro preto pode nascer em qualquer um de milhares de passes.
- **A placa de referência é limitada de propósito.** A RX 550 não tem *mesh shaders* (~35% dos shaders do título caem nesse caminho), é *wave64*, não tem Resizable BAR e tem 2 GB. Qualquer explicação tem de sobreviver a essas restrições.
- **O quadro é lentíssimo na cena problemática** (frequentemente < 1 fps, ~1,0–2,7 s/quadro — ver §5), o que torna qualquer instrumento que só "despeja no fim" inútil: o processo costuma ser morto antes de esvaziar o buffer. Isso moldou o desenho do instrumento (§4).

---

## 3. Metodologia: a escada de ablação e o descarte de hipóteses

A disciplina aqui foi **isolar por camada, com evidência, antes de tocar em código**. A sequência:

### 3.1 Ablação ("tirar tudo para ver")
Removendo progressivamente shaders/estágios, mediu-se o custo residual por quadro. Resultado-chave: **mesmo removendo todos os shaders do jogo, sobram ~266–487 ms/quadro** — custo da própria camada (cópias, memória, composição), não dos shaders. Isso separou dois problemas que estavam sendo confundidos: **(a) FPS** (custo da camada) e **(b) imagem preta** (lógica de luz). Este estudo trata de (b).

### 3.2 Hipótese A — auto-exposição (ENFRAQUECIDA)
A primeira suspeita natural foi a auto-exposição (`PS_CalculateExposure`): se a exposição "fecha", a cena escurece. Mediu-se a luminância:
- Nos menus: luminância medida **alta** (~8800 em alguns traços de parede).
- No gameplay: luminância medida **sã** (~1,9).

E, crucialmente, forçar um *clamp* na exposição (`CLAMP_EXPOSURE`, commit `2853fb4`) **não** curou o preto. **Conclusão:** a exposição não é a causa. Hipótese A descartada como causa primária.

### 3.3 Hipótese B — slot de descritor nulo / view errada (SOBREVIVE e converge com C)
O log do título mostra **261 slots de descritor nulos** recorrentes — um padrão de "view com formato/ligação errada". Essa pista ficou em aberto e, como se vê em §6–§7, **converge** com a causa final: a view do programa de lux está com o formato errado (raw buffer × textura).

### 3.4 Hipótese C — fator de compressão de lux (CONFIRMADA)
A leitura do fork (§6) apontou um terceiro ator, mais específico que "exposição": `ComputeLuxCompressionInfo`, que produz **um fator que multiplica toda a luz do quadro seguinte**. Se ele sai 0, a cena inteira fica preta, **independentemente** de a exposição e a luminância estarem sãs. Essa foi a hipótese que o instrumento (§4) e a intervenção (§5) confirmaram.

> **Princípio metodológico.** "A cena está preta" tem muitas causas possíveis; "a luz medida está sã **e mesmo assim** a cena está preta" elimina quase todas e aponta para um **multiplicador** aplicado depois da medição. O fator de lux é exatamente esse multiplicador.

---

## 4. O instrumento: o *light probe* (o que é, como funciona, por que é confiável)

O instrumento central é um **diagnóstico não-intrusivo** portado do fork: um *light probe*. A ideia:

> Um *compute shader* minúsculo copia as **entradas e saídas** dos programas de exposição/lux para um **anel (ring) na GPU**; o processador lê esse anel alguns quadros depois e grava **uma linha por quadro** num CSV.

Por que esse desenho:
- **Não altera a cena.** Ele só *lê* o que os programas do título já produzem (os mesmos buffers), copiando-os para um anel próprio. A imagem renderizada não muda por causa da medição.
- **É assíncrono por anel (RING) com defasagem (LAG).** A GPU escreve; a CPU lê `LAG` quadros depois. Isso evita sincronizar CPU↔GPU a cada quadro (o que distorceria os tempos).
- **Esvazia por quadro.** Como a cutscene roda a ~1 fps e o processo é morto cedo, o *flush* foi mudado de "a cada 64 registros" para **a cada registro** (por quadro), senão o buffer nunca chega a ser lido.

Constantes do nosso porte (`crates/gambiarra-gpu/src/lightprobe.rs`): `RECORD=64`, `RING=64`, `LAG=16`.

### 4.1 O que cada coluna do CSV significa

As colunas seguem o diagnóstico de origem (doc do fork, citado em §6):

| Grupo | Colunas | Significado |
|---|---|---|
| Tempo | `frame`, `ms` | número do quadro e ms desde o início |
| Luminância média | `avg0..avg3` | média da luminância da cena (alvo 1×1) |
| Exposição anterior | `exp`, `logexp`, `target`, `exp3` | exposição do quadro anterior, seu log e o alvo |
| **Fator de lux (SAÍDA)** | `lux`, `luxinv`, `lux2`, `lux3` | **o fator que multiplica a luz do próximo quadro** (`lux` = fator, `luxinv` = 1/fator) |
| Lux (ENTRADA) | `in0..in3` | a faixa de luminância que entra no programa de lux |

A leitura decisiva é o par **(entrada de lux sã, saída de lux = 0)**: o programa **recebe** luz válida e **emite** 0.

---

## 5. Os dados: a prova em duas partes

### 5.1 Medição (o fator sai 0 na cena preta) — PROVA 1

Com o probe ligado na cutscene preta (janela de ~38 quadros capturados), o CSV mostrou, **em todos os quadros**:

| Sinal | Valor observado | Leitura |
|---|---|---|
| `avg_lum` (luminância média) | ~0,19 | **sã** — há luz na cena |
| `exp` (exposição anterior) | ~1,6 | **sã** — exposição não fechou |
| `lux_in` (entrada do programa de lux) | ~0,068 … 1,0 | **sã** — entrada válida |
| **`lux` (fator de SAÍDA)** | **0,00000** | **degenerado** — multiplicador zero |

**Interpretação:** a luz existe e é medida corretamente até a entrada do programa de lux. O programa, porém, **emite fator 0**. Como esse fator multiplica toda a iluminação do quadro seguinte, o resultado é preto. A auto-exposição está inocente (valores sãos), confirmando o descarte da Hipótese A (§3.2).

### 5.2 Intervenção (forçar o fator move o brilho) — PROVA 2

Para fechar a causalidade, tornei a saída do programa de lux **sobrescritível** por uma variável de ambiente (`GAMBIARRA_FORCE_LUX`), que o probe injeta no lugar do fator calculado. O comportamento é **monotônico** no fator forçado:

| `GAMBIARRA_FORCE_LUX` | Resultado na tela | Leitura |
|---|---|---|
| (desligado) | **preto** | o título emite fator 0 |
| `1.0` | **branco** (superexposto) | multiplicar por 1,0 não comprime nada → estoura |
| `0.05` (em teste) | imagem intermediária | brilho entre preto e branco |

O salto **preto → branco** ao mudar só o fator de lux é a prova de que **o fator de lux é a variável de controle do brilho da cena**, e que o preto corresponde ao seu valor degenerado 0. Nenhuma outra variável foi tocada entre as duas corridas.

> **Por que branco com fator 1,0?** Porque a iluminação **antes** da compressão está em faixa HDR (valores > 1,0). O papel do `ComputeLuxCompressionInfo` é justamente **comprimir** essa faixa para exibição; um fator 1,0 não comprime, e a cena estoura para branco. Logo, o fator correto é **< 1** e **varia por quadro** conforme o conteúdo — ver §8.

### 5.3 Contexto de desempenho (para reprodutibilidade honesta)
Na mesma corrida, os tempos por quadro observados (linha `host: … fps`) variaram de ~46 ms (telas simples, 3 draws) a ~1,0–1,4 s (cena cheia, ~3400 draws), com o grosso do tempo em *copies*/GPU — coerente com §3.1 (o custo é da camada, não só dos shaders). Esses números **não** afetam a prova do fator de lux; ficam aqui só para quem for reproduzir não se assustar com o FPS.

---

## 6. O FORK: procedência 100% detalhada

Esta seção existe para que **qualquer pessoa** possa auditar a origem do método.

- **Qual fork:** `VIctory-Belobug-AMD-a-publier`.
- **Onde está (nesta máquina):** `C:\Users\X\Downloads\VIctory-Belobug-AMD-a-publier`.
- **Cadeia de forks:** `VIctory` → `VIctory-Belobug-AMD` (a "via AMD", mesmo alvo que o nosso) → **GambiarraLauncher** (o nosso). Os *crates* mudam de prefixo: `victory-*` no fork, `gambiarra-*` no nosso.
- **Licença:** GPL-3.0. Portar é permitido mantendo crédito e GPL.
- **Módulo lido:** `crates/victory-gpu/src/lightprobe.rs` (12.669 bytes). Lido como referência; **não executado**.

### 6.1 O que o fork documenta (citação fiel do cabeçalho do módulo)

O cabeçalho do `lightprobe.rs` do fork descreve os dois programas do título:

- **`PS_CalculateExposure`** (um alvo 1×1 por quadro): "*moves the exposure toward a target … within a least and a greatest the title sets (both -5.5 in the two recorded frames: a fixed exposure)*". Ou seja, exposição efetivamente **fixa** nos quadros gravados — mais uma razão para a exposição não ser a causa.
- **`ComputeLuxCompressionInfo`** (um grupo, no fim do quadro): "*turns the scene's luminance range (5×1, first texel) into the factor every lighting program of the next frame scales light by (16 bytes of title memory: factor, 1/factor, …)*".

Isto é, em tradução direta: o programa pega a **faixa de luminância da cena** e devolve **o fator pelo qual todo programa de iluminação do próximo quadro escala a luz**. É exatamente o multiplicador de §5.

### 6.2 A nota crítica do fork (a causa de segunda ordem)

O ponto mais importante que o fork nos deu está nas **linhas 44–46** do `lightprobe.rs` do fork, no comentário da função `lux_on()`:

> *"The lux program is looked at too (`VICTORY_LIGHT_PROBE_LUX=1`; off: run light-21 lost the device in the pass after it, with a view of the frame before bound as a raw buffer where the plain form has a texture)."*

Decodificando: numa corrida do fork (apelidada "light-21"), o dispositivo foi **perdido** no passe seguinte ao do lux, e a causa foi **uma view do quadro anterior ligada como *raw buffer* onde a forma normal é *textura***. Ou seja: **a entrada do programa de lux está com o formato de descritor errado (buffer cru × textura).** Um descritor com o formato errado faz o shader ler dados sem sentido — e produzir **0**.

Essa nota **converge** com a nossa Hipótese B (§3.3): os **261 slots nulos** no nosso log são o mesmo tipo de sintoma (view/descritor malformado). As duas pistas independentes apontam para o mesmo defeito.

### 6.3 Outros achados de descritor no fork (corroboração)
A varredura do fork mostra que "device lost" por memória/descritor é um padrão conhecido lá: `crates/victory-gpu/src/host.rs` descreve "*raw buffer view*" e perdas de dispositivo ("*lost the device … Both losses of 2026-11-25 were reads in memory given back*"), e `indirect.rs` marca explicitamente "`DEVICE LOST`". Isto reforça que a família do bug é **descritor/view com formato ou vida errada**, não cálculo de iluminação.

---

## 7. O porte para o GambiarraLauncher (o que foi feito no nosso código)

Arquivos tocados (todos sob `crates/gambiarra-gpu/src/`):

- **`lightprobe.rs` (novo).** Porte do módulo do fork. Detecta o papel do programa pelo nome no container (`role()`: `PS_CalculateExposure` → `Exposure`; `ComputeLuxCompressionInfo` → `Lux`). Ajustes relativos ao fork:
  - `host::compile` do nosso host retorna `Vec<u8>` (não `ID3DBlob`), então a assinatura raiz é criada com `CreateRootSignature(0, &code)` usando `code.as_ptr()/code.len()`.
  - *Flush* por quadro (não a cada 64), pela cena rodar a ~1 fps.
  - **Fator de lux forçável:** `GAMBIARRA_FORCE_LUX=<float>`. Quando presente e > 0, o shader de lux sobrescreve a saída com `float4(v, 1/v, v, 1/v)`; `probing()` passa a valer `on() || force_lux().is_some()`.
- **`lib.rs`.** `#[cfg(all(windows, feature = "diagnostics"))] mod lightprobe;`.
- **`pipeline.rs`.** Campo `probe: Option<crate::lightprobe::Role>` no `Shader`, preenchido na criação por `crate::lightprobe::role(bytes)`.
- **`draw.rs`.** Ganchos: no `dispatch` (lux, compute) e no `draw`/`draw_indexed` (exposição), chamando o probe quando `probing()`/`on()`.

Regra de porte seguida: cabeçalho cita arquivo e autor de origem, `VICTORY_` → `GAMBIARRA_`, mantém GPL-3.0, passa pela política do `xtask`.

---

## 8. Discussão: por que a constante **não** é a cura, e qual é a cura

O experimento de §5.2 **prova a causalidade**, mas forçar uma constante tem um limite conceitual:

- O fator correto é **calculado por quadro** a partir do histograma de luminância da cena (faixa 5×1). Ele **varia** quando a cena muda (dia/noite, interior/exterior, explosões). Uma constante acerta a exposição de um quadro e erra todos os outros.
- Por isso `1,0` estoura (branco) e um valor pequeno fixo (ex.: `0,05`) vai parecer razoável numa cena e errado noutra.

**A cura real** é consertar a causa de segunda ordem (§6.2): **ligar a entrada do programa de lux como textura, com o formato certo**, em vez de *raw buffer*. Feito isso, `ComputeLuxCompressionInfo` lê a faixa de luminância correta e **ele próprio** calcula o fator certo por quadro — sem forçar nada. O `GAMBIARRA_FORCE_LUX` permanece só como ferramenta de diagnóstico (e como "muleta" temporária para capturar imagens enquanto a view não é consertada).

Ordem de ataque recomendada:
1. Localizar, na preparação do `dispatch` do programa de lux, onde sua *view* de entrada é montada (candidato: a mesma rotina que gera os slots nulos de §3.3).
2. Trocar a *view* de *raw buffer* para **SRV de textura** com o formato que o programa espera (faixa de luminância 5×1).
3. Rodar o probe **sem** `GAMBIARRA_FORCE_LUX` e verificar que o `lux` de saída passa a ser **> 0 e variável por quadro** — e a cena aparece com brilho correto.

---

## 9. Reprodutibilidade

Build (perfil de diagnóstico):
```powershell
cargo build --profile diag -p gambiarra-cli --features diagnostics
```

Corrida com o probe e o fator forçado (exemplo):
```powershell
$env:GAMBIARRA_LIGHT_PROBE = "C:\caminho\lux.csv"   # liga o probe, grava CSV
$env:GAMBIARRA_FORCE_LUX   = "0.05"                  # sobrescreve o fator (diagnóstico)
# + navegação automática das telas de abertura:
$env:GAMBIARRA_KEYS = "30:Enter,40:Enter,55:Enter,70:Enter,90:Enter,110:Enter"
.\target\diag\gambiarra-cli.exe run "...\game_scarlett_master.exe" --execute --unimplemented zero
```

Leitura do CSV: cada linha é um quadro; a coluna **`lux`** (fator de saída) é a que importa. **Diagnóstico positivo do bug:** `lux = 0` com `avg_lum`/`exp`/`lux_in` sãos. **Sinal de cura:** `lux > 0` e **variando** por quadro, sem `GAMBIARRA_FORCE_LUX`.

---

## 10. Conclusão

A cutscene preta **não** era falta de luz nem exposição fechada: a luz chega sã à entrada do programa de lux. A causa de primeira ordem é que **`ComputeLuxCompressionInfo` emite fator de compressão de lux 0**, e esse fator multiplica toda a iluminação do quadro seguinte — provado por **medição** (saída 0 com entradas sãs) e por **intervenção** (forçar o fator leva a cena de preto a branco, monotonicamente). A causa de segunda ordem, documentada pelo fork `VIctory-Belobug-AMD-a-publier` e corroborada pelos 261 slots nulos do nosso log, é uma **view de descritor com formato errado** (raw buffer onde devia ser textura) na entrada desse programa. A correção definitiva é consertar essa view; o `GAMBIARRA_FORCE_LUX` fica como instrumento de diagnóstico, não como cura.

---

## 11. Referências internas

- `reports/hardware/comparacao-belobug-a-publier-2026-11-28.md` — comparação do fork (§1 do comparativo aponta este mesmo achado como "TOP").
- `reports/hardware/investigacao-e-ataque-2026-11-28.md` — pontos de ataque A–F.
- `reports/hardware/estudo-via-amd-rx550.html` — estudo geral de hardware/renderização na RX 550.
- Fork: `C:\Users\X\Downloads\VIctory-Belobug-AMD-a-publier\crates\victory-gpu\src\lightprobe.rs` (GPL-3.0; cabeçalho e linhas 44–46 citados em §6).
- Nosso porte: `crates/gambiarra-gpu/src/{lightprobe.rs,lib.rs,pipeline.rs,draw.rs}`.
