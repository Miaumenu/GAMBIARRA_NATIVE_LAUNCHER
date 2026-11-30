# 20 hipóteses: por que ainda não vemos os personagens no gameplay — e um run que coleta tudo

**Objetivo:** em vez de testar uma hipótese por run (cada um leva ~10 min), levantar **todas as possibilidades** e projetar **UM run instrumentado** que colete dados para testar todas de uma vez.
**Contexto medido (28/11):** o jogo **chega ao gameplay 3D** (até 17.181 draws/quadro, antes 44), a ~0,3 fps, e **crasha por VRAM** (`budget 1651 MB, em uso 3521 MB`, 5819 MB de texturas do título; `Close()` da lista falha com `E_OUTOFMEMORY`). A cadeia de shaders/pipeline (barycentrics) está resolvida. Ainda **não capturamos** um quadro de gameplay (crash antes do present).

> Framegen (FSR FG / FSR4 FG / Fluid Motion Frames) foi **descartado por pesquisa**: a RX 550 (Polaris/GCN4) não suporta nenhuma versão (exigem RDNA1/RDNA4/RX6000+), e framegen precisa de **≥60 fps de base** (piso ~30), enquanto estamos a 0,3 fps. Não ajuda.

---

## Grupo A — Por que não conseguimos VER o gameplay (o crash de VRAM)

| # | Hipótese | Como o run testa |
|---|---|---|
| 1 | **Overcommit de VRAM**: a cena pede 3,5 GB, a RX 550 reserva 1,6 GB → `Close()` OOM. | Relatório de budget/in-use por quadro (flag de contabilidade do cartão). |
| 2 | **Budget de texturas alto** (700 MB residentes por padrão). | Baixar `GAMBIARRA_TEXTURE_BUDGET_MB`; ver in-use cair e se sobrevive. |
| 3 | **Lista de comandos grande demais** (17k draws numa lista) → OOM no `Close()` mesmo com VRAM sobrando. | Flags de submit/split de lista; ver se dividir a lista evita o OOM. |
| 4 | **Residência/eviction não despeja** recursos não usados. | Log de residência/streaming; ver se recursos antigos ficam presos. |
| 5 | **VRAM dos pipelines**: 533+ PSOs (×2 cada no mesh emulado) ocupam memória. | `GAMBIARRA_LIBRARY_TRIM`; medir memória da biblioteca de pipelines. |
| 6 | **Memória espelhada/duplicada** (cópia host + cópia do título das mesmas texturas/buffers). | Dump de memória/mapa; comparar memória do título vs host. |
| 7 | **FSR4 fallback aloca buffers grandes** (o título tenta FSR4, falha, cai para "NewBE"). | Log do FSR; medir memória antes/depois do fallback. |
| 8 | **Framebuffer/intermediários** grandes na resolução atual. | Baixar resolução (360p) e medir a queda de in-use. |
| 9 | **Streaming segura níveis de textura grandes** (`TEXTURE_MAX`/`HELD_LEVELS`). | Limitar nível máximo; ver 5819 MB de texturas cair. |
| 10 | **Estruturas de BVH/ray-tracing** ocupam VRAM mesmo sem uso. | `GAMBIARRA_BVH_BUILDER=0` (já no perfil) + contabilidade; ver fatia da BVH. |

## Grupo B — Mesmo chegando ao gameplay, os personagens renderizam?

| # | Hipótese | Como o run testa |
|---|---|---|
| 11 | **Shaders ainda capados** (>32 registradores) → esses personagens ficam invisíveis. | `GAMBIARRA_MESH_SIG=1`: contar shaders distintos recusados e seus nomes. |
| 12 | **Barycentrics emulado gera geometria errada/degenerada** (triângulos sem área, personagem "explodido"). | Captura do quadro de gameplay: olhar se há geometria rasgada. |
| 13 | **Convenção de vértice provocador errada** (canto 0 ≠ provocador) → baricêntricos invertidos → shading/UV errados no personagem. | Captura: personagem com textura torta/espelhada. |
| 14 | **Skinning quebrado**: personagens são malhas *skinned* (ossos); se o skinning falha, colapsam num ponto → invisíveis. | Captura + contagem de draws de personagem que executam vs somem. |
| 15 | **Mesh scratch estoura** (buffer de 64 MB embrulha para 0 e sobrescreve) → geometria de personagem corrompida com muitos draws. | Aumentar `GAMBIARRA_MESH_SCRATCH_MB`; ver se muda a imagem. |
| 16 | **Draws de personagem descartados** por pipeline "being made" (compilação assíncrona não terminou). | Log de `dropped ... (N being made)` no quadro de gameplay. |
| 17 | **`FORCE_LUX=0.05` escurece demais** aquela cena (não é shader, é exposição; o fator correto é por-quadro). | Testar sem FORCE_LUX e com valores diferentes; comparar. |
| 18 | **Texturas de personagem não transmitidas** → personagem sem textura (preto/invisível). | Log de streaming; ver se as texturas de ped chegaram. |

## Grupo C — Performance e caminho (0,3 fps)

| # | Hipótese | Como o run testa |
|---|---|---|
| 19 | **O tempo do quadro é da camada/memória, não dos shaders** (já medido em parte: cópias dominam). | `GAMBIARRA_GPU_TIMING` + `copystat`: fatiar prepare/copies/GPU/copyback. |
| 20 | **Framegen não ajuda** (HW não suporta + base baixa demais). O ganho real é **memória** (grupos A/C). | — (decidido por pesquisa; ver topo). |

---

## ACHADO-CHAVE: a causa do crash de `Close()` é `JOIN_LISTS`

O crash `host command list did not close (E_OUTOFMEMORY)` **sem** device-removed vem de o layer fundir **48 listas do host numa única lista nativa** (`GAMBIARRA_JOIN_LISTS`, padrão 48). Num quadro de 17k draws, essa lista nativa fica gigante e o `Close()` fica sem memória. **`GAMBIARRA_JOIN_LISTS=1`** faz cada lista nativa ser pequena → o `Close()` não estoura → **o quadro de gameplay sobrevive e pode ser capturado.** Levers complementares: `GAMBIARRA_ASYNC_SUBMIT=1`+`GAMBIARRA_SUBMIT_DEPTH=8` (com relay), `GAMBIARRA_SKIP_PIPELINES=<hash>` (descartar pipelines pesados específicos). `SPLIT_WAITS`/`LIST_POOL` ficam no padrão.

## Catálogo de instrumentação (o que cada flag coleta)

Build com a feature **`diagnostics`** → a linha de VRAM `budget NNNN MB, in use NNNN MB` sai **automática** (uma vez por "memory line", ~1×/s).

| Flag | Vale | Coleta |
|---|---|---|
| `GAMBIARRA_CARD_ACCOUNTING=1` | (A) | onde a VRAM do cartão está e o que os slots de textura "devidos" precisam quando falta espaço |
| `GAMBIARRA_MEMORY_MAP=1` (padrão on) | (A) | passeio pelo espaço de endereços: maiores grupos de alocação privada |
| `GAMBIARRA_CARD_SPANS=1` | (B/C) | quanto o cartão trabalha em cada submissão (timestamps da própria GPU) |
| `GAMBIARRA_GPU_TIMING=1` (perturba — run separado) | (C) | tempo por lista + resumo por comando (precisa DRED=1) |
| `GAMBIARRA_D3D12_DRED=1`\|`light`\|`faults` | (D) | em device-removed: endereço do fault, comando onde parou, pipelines ligados. `faults` é leve/seguro |
| `GAMBIARRA_FAULT_BOOK=<file>` (+`_AT`) | (C/A) | livro de write-faults na memória de view (bloco, quando no quadro, o que esperou) |
| `GAMBIARRA_STACKS=<s,s,s>` | (B) | pilha de cada thread nos tempos dados — onde a CPU/esperas vão |
| `GAMBIARRA_TIMELINE=<t,n,file>` (+`_FRAMES`,`_AT`) | (B) | trace Chrome (chrome://tracing) de alguns quadros entre threads |
| `GAMBIARRA_MESH_SIG=1` | (B11) | lista entradas do PS; conta shaders capados por >32 registradores |
| `GAMBIARRA_DUMP_TARGETS=1` (+CAPTURE) | (B) | dump dos render-targets do título em PNG (inclui formatos não-apresentáveis) |
| `GAMBIARRA_LIBRARY_TRIM` / `TEXTURE_BUDGET_MB` / `TEXTURE_MAX` / `DISPLAY_MODE` | (A) | reduzir VRAM de pipelines/texturas/framebuffer |

Observações da subagente: `LIST_SLOTS` é diagnóstico por-draw (não é cap); `CARD_STEPS/BUFFERS/COPIES_IN_PLACE/EXACT_BACK` emitem linha por quadro mas são toggles de comportamento; `SHADER_CENSUS/DESC_WHY/WAVE_WHY` são de tempo-de-tradução (offline); `SHADER_SWITCHES` é compile-time.

## O run único que coleta tudo — montado

**Build:** `--features diagnostics` (a linha de VRAM é automática).

```
GAMBIARRA_JOIN_LISTS=1          # sobreviver ao Close() do quadro de 17k draws (A/key)
GAMBIARRA_FORCE_LUX=0.05        # exposição (ver a cena)
GAMBIARRA_DISPLAY_MODE=640x360  # (A8) reduzir framebuffer
GAMBIARRA_TEXTURE_BUDGET_MB=400 # (A2/A9) médio: carrega o mundo sem estourar
GAMBIARRA_CARD_ACCOUNTING=1     # (A) onde está a VRAM e o que falta
GAMBIARRA_MEMORY_MAP=1          # (A) maiores alocações
GAMBIARRA_CARD_SPANS=1          # (B/C) ocupação da GPU por submissão
GAMBIARRA_D3D12_DRED=faults     # (D) detalhe de device-removed, leve
GAMBIARRA_CAPTURE=<dir> GAMBIARRA_CAPTURE_WORLD=1 GAMBIARRA_CAPTURE_FRAMES=<faixa densa>  # (B) ver os personagens
GAMBIARRA_KEYS=<nav>
```

Isso dá, de UMA corrida que sobrevive ao gameplay: a imagem dos personagens (B), o que ocupa a VRAM (A), a ocupação da GPU (C), e o motivo de qualquer crash (D). Depois, se preciso, uma corrida de **controle** com `GAMBIARRA_MESH_TEST=skip` (sem personagens) para comparar memória/imagem, e uma de **timing** com `GAMBIARRA_GPU_TIMING=1` (que perturba, por isso separada).

---

## RESULTADOS do run-ouro (28/11, `JOIN_LISTS=1` + contabilidade)

**1. O crash foi resolvido.** Com `GAMBIARRA_JOIN_LISTS=1`, o jogo **não crasha mais** na cena pesada — rodou os 800s inteiros, renderizando o mundo (pico **19.358 draws/quadro**). O `Close()` deixou de estourar porque as listas nativas ficaram pequenas. (Hipótese A3 confirmada e resolvida.)

**2. O "preto" é a tela de LOADING, não bug de shader/lux.** A captura do gameplay (frame 1969, 17.035 draws) mostra **fundo preto com a dica "você pode carregar duas armas curtas e duas armas longas..."** — o jogo **renderiza o mundo (17k draws) mas continua na tela de loading**. (Hipóteses B12–B18 descartadas como causa do preto: a geometria renderiza; o que falta é o loading **terminar**.)

**3. Por que o loading não termina = VRAM (o gargalo real).** A contabilidade:
- `card accounting: room false, the card **3004 MB in use of a budget of 1615 MB**` — estoura ~1400 MB; o Windows **pagina**, e por isso roda a **0,1 fps**. A esse ritmo o loading do mundo é glacial — na prática não termina.
- **Onde a VRAM está:** `**2604 MB de "windows"** (memória do título espelhada) sobre 2424 MB de memória do título` + `**1409 MB são read-only input (a GPU nunca escreve — poderiam viver no cartão, sem cópia de volta)**`. Mais 410 MB de cópias de textura do host.
- Ou seja: **o maior consumidor é a memória espelhada do título (2604 MB), e 1409 MB dela é duplicação read-only otimizável.** (Hipóteses A1/A6 confirmadas; A2/A9 secundárias.)

**CONCLUSÃO:** a cadeia shader/pipeline está resolvida, o crash está resolvido (`JOIN_LISTS=1`), e **o único muro é a memória**: o mundo precisa de ~3 GB de VRAM local e a RX 550 reserva ~1,6 GB.

### Correção da análise de memória (mapeamento do código, 28/11)

A leitura inicial de que as "windows" (2604 MB) enchiam a VRAM estava **errada**. As windows read-only já vivem em **memória do sistema** (heap `D3D12_HEAP_TYPE_CUSTOM` + `MEMORY_POOL_L0`, lida pela GPU via PCIe, **sem ReBAR, sem duplicata em VRAM**) — contam no *shared* (NON_LOCAL, 8,5 GB, sobra), não no *local* (os ~1615 MB que estouram). A conta `card accounting ... in use of a budget` é a VRAM **LOCAL** (`DXGI_MEMORY_SEGMENT_GROUP_LOCAL`).

**Os verdadeiros consumidores da VRAM local são:**
1. **Cópias de *buffers* do título na placa** — `GAMBIARRA_CARD_BUFFERS` está **ligado por padrão** e põe até `GAMBIARRA_CARD_BUFFERS_MB`≈512 MB de buffers grandes num heap `DEFAULT` (VRAM).
2. **Cópias de textura do host + render targets** (o grosso da linha de `resource.rs`).

**Levers SEM ReBAR (o alvo certo):**
- `GAMBIARRA_CARD_BUFFERS=0` — empurra as cópias de buffer para a RAM do sistema (−até 512 MB VRAM; custo: skinning/BVH 4,5→50 ms numa via).
- `GAMBIARRA_CARD_BUFFERS_MB`=baixo — limita quanto de buffer vai à VRAM.
- `GAMBIARRA_TEXTURE_BUDGET_MB`=baixo + resolução menor — corta cópias de textura e render targets.
- `GAMBIARRA_INPLACE=1` — para windows sobre memória privada do título, abre um heap L0 sobre as próprias páginas (zero cópia), mas libera *sistema*, não VRAM (risco: título não pode liberar/VirtualProtect essas páginas).

O `WINDOWS_BAR_MB` (heap `GPU_UPLOAD`) precisa de ReBAR e se auto-desliga na RX 550; `CARD_WINDOWS_MB` vai na direção errada (põe windows EM VRAM). `SECTION_WINDOW` não existe no código.

### Iterações de redução de VRAM (28/11, medido)

1. **`CARD_BUFFERS=0` + `TEXTURE_BUDGET_MB=250` + 360p display:** VRAM local 3004 → **2702 MB** (texturas caíram para 286 MB). Ainda ~1100 MB acima do budget (1596). A conta local+shared revelou: **shared 9406 MB** (as windows vivem aqui, com folga — confirmando que windows NÃO são o problema de VRAM), **local 2702 MB** com só 286 MB de texturas → **o resto (~2400 MB) são render targets.**
2. **Causa dos render targets grandes = o título renderiza em 4K interno** (alvos RGBA16F de ~66 MB cada; G-buffer+shadow maps+intermediários 4K ≈ 1–2 GB). O display baixo (360p) não muda isso — é a resolução **interna** que conta.
3. **`GAMBIARRA_RENDER_SIZE=1280x720`** (força o render interno a 720p; aplicado: log `title renders at this size inside w=1280 h=720`): VRAM local cedo **1064 MB — ABAIXO do budget de 1723**. 720p tem ~9× menos pixels que 4K → os render targets encolhem de ~2000 MB para ~220 MB. **Este é o lever certo para a VRAM local.** Verificação no gameplay (17k draws) em curso.

**Resumo do caminho de memória:** `GAMBIARRA_RENDER_SIZE=1280x720` (o menor modo VÁLIDO na tabela do título — 960×540 é rejeitado) + `CARD_BUFFERS=0` + `TEXTURE_BUDGET_MB` baixo. Tudo sem ReBAR, só flags.

### VEREDITO FINAL (28/11) — muro de capacidade confirmado por medição

| Config | VRAM local em uso | fps | cabe? |
|---|---|---|---|
| Padrão (4K) | 3004 MB | crashava | não (crash) |
| `CARD_BUFFERS=0` + texturas 250 | 2702 MB | 0,1 | não |
| **+ `RENDER_SIZE=720p`** | **1848 MB** | 0,3 | quase |
| **+ texturas 120** | **1925 MB (estável, piso)** | **0,3–0,8** | **não (budget 1682, ~240 MB acima)** |

Detalhamento do piso de 1925 MB: texturas **220 MB** + render targets 720p **~220 MB** + **~1485 MB "outros"** (buffers DEFAULT do jogo + windows que o driver migra para a VRAM por serem lidas a cada quadro) — e esse "outros" **não é cortável por flag**.

**Conclusão:** depois de cortar render (4K→720p, −~2 GB), buffers (`CARD_BUFFERS=0`) e texturas, o **piso da cena é ~1925 MB**, e a RX 550 reserva **~1682 MB** — faltam **~240 MB**. O jogo **não crasha** (`JOIN_LISTS=1`), **renderiza o mundo** (17k draws) e o fps subiu de 0,1 para 0,8, mas o overcommit de 240 MB pagina e o **loading não termina** (o mundo transmite no fundo mas nunca entrega o gameplay). É um **limite de CAPACIDADE da placa** (2 GB + sem ReBAR), exatamente a conclusão dos estudos de memória: a cadeia de software (barycentrics → crash → VRAM) está toda resolvida/maximizada; faltam ~240 MB de VRAM que esta placa não tem. Para jogar de fato: placa com ≥3–4 GB ou com Resizable BAR (que destravaria pôr as windows read-only em VRAM mapeada sem duplicar).
