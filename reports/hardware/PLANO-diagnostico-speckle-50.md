# Plano de diagnóstico do speckle 3D (RX 550) — 50 hipóteses + ferramenta de captura total

**Objetivo imediato:** renderizar **qualquer coisa limpa** na tela para o usuário ver.
**Problema:** a cena 3D renderiza (geometria perfeita, depth limpo) mas sai coberta por **speckle rainbow por-pixel**, finito (não é NaN no compose — ver teste `COMPOSE_MARK`), determinístico por cena, concentrado na vegetação/chão (~24% da metade inferior), dominante magenta.
**Método novo:** parar de testar 1 switch por run. Construir **uma ferramenta** que, em **um único frame**, dá o perfil **numérico** de **todos** os render targets (NaN/Inf/min/max/média/lixo por canal) + censo de pipelines + residência — para achar **onde** o lixo entra, de uma vez.

---

## Já DESCARTADO com evidência (não repetir)

| Hipótese | Como caiu |
|---|---|
| Mesh / barycentrics | Depth limpo (geometria perfeita); emulação de `SV_Barycentrics` verificada correta (pesos float3 por canto, modo de interpolação casado). |
| Decode BC / BCPack | Menus/2D usam o MESMO decode e renderizam perfeitos. |
| Residência / eviction de textura | render 640×360 (libera VRAM) → 24,0% (= baseline); só ~6% texturas não-residentes vs 24% speckle; switches `STALE_TEXTURES`/`KEEP_SHOWN`/`SHOW_AFTER`/upload = sem efeito. |
| Lux / exposição | Cena iluminada (lum ~0,3, exp ~1,5); não é amplificação de preto. |
| Composite (`compose.rs`) | "over" premultiplicado correto; `COMPOSE_MARK` mostra **sem NaN/Inf** no plano de cena → lixo é finito e vem de antes. |
| Descritor nulo | View indices "clamped to null slot" → lê 0 (não lixo). |

---

## As 50 hipóteses (agrupadas) — cada uma com o sinal que a ferramenta checa

### A. Não-finito / numérico na sombreação (NaN/Inf/overflow)
1. `normalize()` de vetor ~zero → NaN.
2. Divisão por zero (1/x, a/b) em material/iluminação.
3. `rsqrt(0)` / `sqrt(negativo)`.
4. `log/log2(0 ou negativo)` (tonemap/PBR).
5. `pow(negativo, fracionário)`.
6. `acos/asin` fora de [-1,1] (dot não-normalizado).
7. `0 * Inf = NaN` (falloff de luz).
8. Registrador de saída do shader não-escrito (canais nunca escritos).
9. `madd/fma` mal-traduzido → Inf.
10. fp16 overflow → Inf (caminho GCN half).
**Sinal:** a ferramenta conta NaN/Inf por canal em cada target → acha o primeiro target com NaN/Inf>0.

### B. Tradução wave/GCN (wave32→wave64)
11. Split wave32→2×wave64 errado → lixo em metade das lanes.
12. Cross-lane (`WaveReadLaneAt`, shuffle, ballot) lendo lanes erradas.
13. Quad/derivadas (`ddx/ddy`) no quad errado → mip/lixo.
14. Reduções de wave (`WaveActiveSum`, prefix) com partição errada.
15. Indexação de LDS (groupshared) errada sob split.
16. Helper-lanes (pixels demovidos) contribuindo lixo.
**Sinal:** padrão do lixo correlacionado a 32/64 lanes; targets de passes que usam wave ops (censo de pipeline marca quais).

### C. Caminho mesh-as-compute (posição OK, outros atributos?)
17. Compute do mesh escreve posição mas NÃO alguns atributos por-vértice (scratch fica lixo).
18. Offset de dword errado para um atributo no layout do scratch.
19. Overflow/wrap do scratch (`place()` wrap-to-0) corrompendo atributos.
20. Record por-primitiva lido com stride errado → flat attr lixo.
21. `NAME_BV{k}` endereçando canto errado (off-by-one) em alguns layouts.
22. Pipelines mesh recusados pelo cap de 32 regs desenhados por fallback com lixo.
**Sinal:** dump dos atributos do scratch; comparar speckle em superfícies mesh vs não-mesh.

### D. Descritor / binding / bindless
23. Textura por índice aponta pra host texture com memória não-preenchida (lixo), não neutral.
24. TIPO de descritor errado (buffer SRV onde era textura; formato trocado).
25. Root constant / CBV com dado velho/lixo (constantes por-draw erradas).
26. Sampler trocado → endereçamento errado → leitura lixo.
27. Stride/offset de slot do heap errado em algumas faixas.
28. UAV onde era SRV (ou vice-versa).
**Sinal:** censo de descritores; stats dos buffers de constantes.

### E. Buffers não-inicializados / não-sincronizados
29. UAV/structured buffer não-inicializado lido por-pixel (grid de luz clusterizada, buffer de GI probe).
30. "Janela" de memória do título não-sincronizada antes de um draw ler (dado velho/lixo).
31. Buffer de constante/instância não-enviado → dado por-instância lixo.
32. Estrutura de luz clusterizada/tiled lida fora dos limites → lixo.
33. Recurso reservado/sparse (tiled) com tile não-mapeado lido como indefinido no tier da RX 550.
**Sinal:** stats dos UAVs/buffers lidos; zerar UAVs no alloc (teste) e ver se o speckle some.

### F. Vértice / atributo (geometria não-mesh)
34. Stride/formato de vertex buffer mal-interpretado → atributos lixo.
35. Fetch de formato empacotado (R10G10B10A2, half) decodificado errado.
36. Stream de instância errado.
**Sinal:** comparar passes indexados normais vs mesh no censo.

### G. Post / tonemap / exposição / FSR
37. Tonemap lendo LUT/valor de exposição lixo.
38. FSR/upscaler lendo motion vectors lixo → ghosting/lixo.
39. FSR lendo history/depth não-inicializado → lixo.
40. Bloom/SSAO/SSR lendo buffer não-inicializado, combinado aditivamente.
41. Dither/noise (LOD fade, TAA jitter) com padrão/threshold quebrado → speckle.
42. Auto-exposição realimentando ganho extremo em alguns pixels.
**Sinal:** stats do target ANTES e DEPOIS de cada passe de post; `PRESENT_TARGET` isola o intermediário.

### H. Formato / decode / tiling
43. Um formato BC específico (BC6H HDR, modo BC7) decodificado errado para texturas de mundo.
44. Detile/deswizzle errado para um modo de tiling específico (mundo difere de menu).
45. sRGB vs linear trocado num target (provável cor errada, não speckle).
46. Render target criado com formato errado (typeless resolvido errado).
**Sinal:** stats por formato; dump de uma textura de mundo específica decodificada.

### I. Estado de pipeline / setup
47. Blend errado (aditivo onde era alpha) → acumula lixo.
48. Depth test/write errado (mas depth está limpo).
49. MSAA/sample-rate shading trocado → lixo em bordas.
50. Viewport/scissor/render-target-array-index errado num passe.
**Sinal:** censo de estado de pipeline por passe.

---

## A FERRAMENTA: "frame-stats" — perfil numérico total do frame

**Ativação:** `GAMBIARRA_TARGET_STATS=1` (junto de `GAMBIARRA_DUMP_TARGETS` + `GAMBIARRA_CAPTURE` + `GAMBIARRA_CAPTURE_WORLD`). Reaproveita o **readback real** que o dump já faz (não custa passe extra).

**Saída:** um CSV `stats-frame-<N>.csv` na pasta de captura, **uma linha por render target**, com:
- `idx, addr, width, height, format, channels`
- por canal (até 4): `min, max, mean, nan, inf, neg, zero, sat` (sat = saturado ao máximo do formato)
- `extreme_frac` (fração de pixels "lixo": canais nos extremos / alta variação local)

**O que isso resolve de uma vez:**
- Acha **o primeiro target** (em ordem de escrita) com `nan>0`, `inf>0` ou `extreme_frac` alto → **onde o lixo entra**.
- Diz o **tipo**: NaN/Inf (grupos A/B/E) vs finito-extremo (H/C/G) vs aleatório (E/D).
- Checa dezenas de hipóteses **sem um run por hipótese**.

**Complementos já existentes (reusar na mesma coleta):**
- `GAMBIARRA_DUMP_TARGETS` — PNG de cada target (visual).
- `GAMBIARRA_PRESENT_TARGET=WxH:fmt:n` — apresenta um intermediário isolado.
- `GAMBIARRA_MESH_SIG=1` — censo de inputs de pixel shader de mesh (barycentrics/dropped).
- `GAMBIARRA_LIGHT_PROBE`/`_LUX` — exposição/lux por quadro.
- `GAMBIARRA_COMPOSE_MARK=1` — marca não-finito no compose (já usado: sem NaN lá).

**Extensões a adicionar depois, se o CSV apontar:**
- Zerar UAVs/heaps no alloc (`GAMBIARRA_ZERO_UAV=1`) — teste do grupo E.
- Censo de pipeline por passe (nome, wave ops, refusado) ligado ao target que escreve.
- Dump de uma textura de mundo decodificada (grupo H).

---

## Ordem de ataque (com a ferramenta)
1. Rodar 1x com `TARGET_STATS=1` → ler o CSV → achar o primeiro target com lixo e o tipo.
2. Se NaN/Inf: isolar o passe (grupos A/B); se finito: ver se é textura/buffer (D/E/H) ou post (G).
3. Teste `ZERO_UAV` se apontar buffer não-inicializado.
4. Meta paralela: `PRESENT_TARGET` no primeiro buffer LIMPO (antes do lixo) → **renderizar algo limpo na tela** já, mesmo que degradado.

---
---

# PARTE 2 — 50 hipóteses da TELA CINZA (loading infinito, 30 fps, sem 3D)

> **Regra do projeto:** esta ferramenta só CRESCE. A Parte 1 (speckle/preto) acima fica intacta; aqui ADICIONAMOS, nunca removemos.

**Sintoma novo (28/11, relato do usuário):** não é mais preto. É **cinza com spinner de carregamento infinito, a 30 fps**. Diferente do preto antigo (que oscilava 0→1→0 fps, "tentando carregar"), este roda liso a 30 fps mas **nenhum 3D entra**. Diagnóstico: o render-loop e o present funcionam (desenham o loading UI), mas a **lógica de carregamento está travada esperando algo que nunca fica pronto** — um gate de loading/streaming/API, NÃO um problema de renderização.

## As 50 hipóteses (grupos) — cada uma com o sinal que a ferramenta captura

### J. Uma API que o jogo *polla* devolve valor travado (`--unimplemented zero` ou stub errado)
51. Import não-implementado devolve 0 onde o jogo espera handle/"ready" não-zero → polla pra sempre.
52. API "query load progress / is ready" sempre devolve 0% / false.
53. XGameSave async "is complete" nunca true (stub do save — vimos "arquivo já está sendo usado").
54. XStorage/mount devolve "pending" pra sempre.
55. XUser sign-in gate nunca "ready".
56. XGameUi/overlay "dismiss" callback nunca dispara → gate de UI preso.
57. Stub de rede/online (presence) bloqueia o load single-player.
58. Check de licença/entitlement em loop.
59. Clock/QPC stub devolve constante → timeout de "desistir/avançar" nunca passa.
60. Event/Wait API (CreateEventEx/SetEvent/WaitForSingleObject) stub → wait nunca satisfeito.

### K. DirectStorage / streaming de assets nunca completa
61. Request dstorage enfileirado mas nunca marcado "done" (status array preso).
62. Evento/fence de conclusão do dstorage nunca sinalizado.
63. Arquivo/pacote (RPF) requerido não encontrado → loader re-tenta/bloqueia.
64. Decompressão (BCPack/oodle/zlib) de um asset de boot falha em silêncio.
65. Check "tudo residente?" do streaming nunca passa (budget/residência 2 GB).
66. Fila de prioridade do dstorage mata de fome o conjunto de boot.
67. Handle/abertura de arquivo stub devolve inválido → leitura em loop.
68. Tamanho/CRC esperado de um arquivo diverge → re-tenta.

### L. Trabalho de GPU que o loader espera
69. Um passe de boot (bake/init) é um pipeline que a gente PULA (skip-list) → saída nunca escrita → loader espera.
70. Fence que o jogo espera nunca atinge o valor (timeline da nossa queue torta).
71. Query (oclusão/timestamp) que o loader lê nunca volta.
72. O passe de BAKE de personagens/decoração nunca sinaliza "done".
73. Build de BVH/accel-structure (RT) que o loader espera — RX 550 sem RT; stub nunca "constrói".
74. Compilação de shader que o loader espera trava (quarentena de crash do compilador).
75. MakeResident/"tornar residente" que o loader espera nunca completa.
76. Copy/upload (bake de textura) que o loader espera nunca termina.

### M. Máquina de estados do loading / primitivas de sync
77. Thread de loading bloqueada num semáforo que nunca liberamos.
78. Worker que o jogo criou está preso (stub do thread pool).
79. Callback/completion routine/APC registrado nunca é entregue.
80. Mensagem de janela/sistema (WM_*) que o jogo espera nunca é postada.
81. Spin num flag compartilhado que um worker/GPU deveria virar e não vira.
82. Wake de condition variable que nunca acontece.
83. O jogo espera o contador de present/frame-index chegar a N.

### N. Gates de memória / residência
84. O jogo espera uma alocação de heap/pool que falha em silêncio → re-tenta.
85. Recurso reservado/tiled cujos tiles nunca mapeiam → "not ready".
86. Sync da "janela" de memória unificada nunca reporta pronto.
87. Um budget de VRAM que o loader exige nunca é atingido (2 GB) → loop.

### O. Gates de init do runtime de console
88. XGameRuntimeInitialize / FeatureIsAvailable devolve inesperado → loop de init.
89. Gate de init de áudio (XMA/XAudio) nunca pronto.
90. Gate de init de input/controle.
91. Callback de "primeiro frame apresentado" que o loader espera.
92. Estado de PLM (process lifecycle) / suspend-resume.

### P. Dados / conteúdo
93. Parse de manifest/metadata falha → loader não avança.
94. Load de localização/strings falha.
95. Load de save/profile devolve errado → load de personagem/mundo bloqueado (o lock do save que vimos).
96. Check de versão/build-id diverge → loader em loop.

### Q. Específicos da nossa camada
97. Uma API hookada devolve HRESULT errado (S_OK vs pending) → o jogo lê como "nunca done".
98. `zero` vs `trap`: o `zero` faz um poll parecer "pending" pra sempre (alguns deveriam devolver "done"/não-zero).
99. O log-once esconde um stub pollado quente (só vemos uma vez) — **corrigido pelo profiler de chamadas quentes**.
100. O present roda (30 fps) mas "avançar loading" do título depende de uma timeline de GPU que não avançamos durante o loading.

## NOVOS instrumentos (adicionados ao lado dos existentes)

- **`GAMBIARRA_HOT_IMPORTS=1` — profiler de imports não-implementados quentes** (thunks.rs): a cada 2 s loga os imports `dll!symbol` mais chamados e a TAXA (delta). O que o jogo polla sem parar durante o cinza pula na lista = o gate (grupos J/O). **Resolve o cego do log-once (#99).**
- *(a seguir, se o profiler não bastar)* log de status do dstorage por request (grupo K), log de fences/queries que o jogo espera (L/M), censo de pipelines pulados no boot (#69).

## Ordem de ataque (cinza)
1. Rodar com `GAMBIARRA_HOT_IMPORTS=1` → ver o import mais pollado durante o cinza = o gate.
2. Implementar a API que falta (ou devolver o valor "done" certo em vez de 0).
3. Se não for import: dstorage (K) → fence/wait (L/M).
