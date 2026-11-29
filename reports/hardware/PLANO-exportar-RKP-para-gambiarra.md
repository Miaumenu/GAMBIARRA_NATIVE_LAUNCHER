# Plano: o que exportar do RKP-Nativo para o GambiarraLauncher

**Data:** 29/11/2026. **Objetivo:** listar, sem omitir nada, tudo que já foi
cruzado entre o RKP-Nativo (engenharia reversa + decisões de arquitetura) e o
código do gambiarra — o que **já foi verificado** (com veredito) e o que
**ainda não foi verificado**. A partir disso, um plano de implementação
priorizado.

> O RKP-Nativo é clean-room (proibido portar/consultar código de outros
> projetos). O gambiarra **não tem essa restrição** — pode absorver técnicas,
> números e lições livremente. "Exportar" aqui significa **aplicar a lição**
> no código do gambiarra, nunca copiar bytes do jogo (nenhum dos dois
> projetos faz isso).

---

## PARTE 1 — JÁ VERIFICADO (visto, com veredito)

| # | Achado do RKP | Veredito no gambiarra | Evidência |
|---|---|---|---|
| 1 | Bug `OMSetBlendFactor(NULL)`: D3D12 trata `NULL` como `{0,0,0,0}`, não `{1,1,1,1}` do D3D11 — achado ao reescrever a lógica de junção de listas do RKP (que precisa resintetizar estado manualmente) | **Não se aplica.** `blend_factor()` em `draw.rs:5830` só repassa a chamada do título pro D3D12 real; não há lógica de restauração de estado nossa que possa injetar `NULL` por engano | `crates/gambiarra-gpu/src/draw.rs:5830` |
| 2 | Repetição de rehydration de BVH: 66,8% das estruturas desempacotadas de novo por nunca copiar de volta a árvore — 5,5–7,4× de ganho ao corrigir | **Já protegido.** `memory.rs` tem rastreamento de staleness por página (`taken: u64`, comparação `wrote > held.taken`). O próprio comentário do código documenta ter observado o mesmo padrão numa run antiga ("run light-3: a quarter of the structures unpacked a second time") — o design atual parece ser a correção | `crates/gambiarra-gpu/src/memory.rs:48-55, 128-129, 570-574` |
| 3 | Mecanismo de junção de listas do RKP precisa resintetizar estado nas fronteiras (risco de esquecer algo) | **Não se aplica — design diferente.** `GAMBIARRA_JOIN_LISTS` concatena listas host **já gravadas** (cada uma com seu próprio estado completo); não resintetiza nada manualmente | `crates/gambiarra-gpu/src/host.rs:3305-3351` |
| 4 | Wave64→wave32 (27 compute shaders recusados pela NVIDIA, LDS em ramo por lane) | **Não se aplica.** RX 550/GCN4 é wave64 **nativo**, igual ao console — não precisa dividir em 2 metades de 32. O gambiarra já roda os compute shaders sem essa classe de recusa (15k+ draws alcançados) | — |
| 5 | BCPack: confirmado que não existe decoder por software no exe, e nenhum arquivo desta build usa o bloco que ativaria o caminho BCPack (só zlib) | **Confirmado dead code nesta build**, não é bug. `bcpack.rs` está corretamente ligado via `dstorage.rs`, só nunca é exercitado porque o jogo não usa esse formato aqui | `crates/gambiarra-formats/src/bcpack.rs`, `crates/gambiarra-hle/src/modules/dstorage.rs` |
| 6 | **TLS slot 0 — ADR 0002 (abandonado) vs ADR 0006 (técnica final)**: o RKP tentou primeiro reescrever `mov r64, gs:[0x58]` por *thunks* em 53.246 pontos — **abandonou** essa técnica por ser uma varredura de padrão de bytes, não uma decodificação real (risco de colisão de bytes dentro de dados/tabelas), e por violar a regra de nunca tocar instrução do jogo. Trocou por: reservar o próprio slot 0 de TLS no `.exe` (que o Windows sempre dá ao executável principal) e copiar o modelo `.tls` do jogo pra lá via callback — **zero bytes do jogo tocados** | ⚠️ **O gambiarra usa a técnica ABANDONADA pelo RKP** — mesmo número exato, **53.246** ocorrências, reescritas como `call thunk; nop4` via varredura de padrão de bytes (não decodificação). O próprio comentário do código reconhece o risco ("a byte match, not a decode... checked against a full disassembly" — validado manualmente uma vez, não garantido programaticamente) | `crates/gambiarra-loader/src/tls.rs:76-106` |
| 7 | Contabilidade de depth+stencil: o RKP achou a resposta do orçamento do console contando 8 bytes/pixel em vez dos 4+1 bytes reais do RDNA2 (2 planos) | **Provavelmente já correto.** A tabela `element()` do gambiarra já trata os formatos de depth+stencil do console como "3 bytes por texel, dois planos" — não achei o padrão de 8 bytes/pixel. Não confirmei 100% se essa tabela é a mesma usada nas respostas de orçamento pro título (teria que rastrear os call sites de `GetResourceAllocationInfo`) | `crates/gambiarra-gpu/src/resource.rs:129-133, 243-245` |

---

## PARTE 2 — AINDA NÃO VERIFICADO (não visto, precisa investigar)

Organizado por fonte no RKP, com o que cada item perguntaria ao código do gambiarra.

### Dos ADRs (decisões de arquitetura)

| ADR | O que verificar no gambiarra |
|---|---|
| **0004 — addrlib GFX10** | O gambiarra tem tiling/detiling GFX10 (RDNA2) completo e correto? Se houver lacunas (formatos faltando, modos de tiling não cobertos), a `addrlib` pública da AMD é uma referência livre (não é código de nenhum dos dois launchers) que poderia fechar gaps. |
| **0005 — FFmpeg pro XMA2/Opus** | Como o gambiarra decodifica XMA2 hoje? O RKP confirmou que o decoder WMA Pro nativo do Windows Media Foundation **falha** contra o bitstream XMA2 real do jogo (`MF_E_INVALIDMEDIATYPE`, depois `MF_E_TRANSFORM_NEED_MORE_INPUT` com 0 bytes de PCM). Se o gambiarra usa Media Foundation pra isso, pode ter o mesmo problema (áudio quebrado/ausente?). |
| **0007 — Alinhamento 2 MiB no `XMemVirtualAlloc`** | Quando o jogo reserva memória com `MEM_LARGE_PAGES`, o gambiarra passa o alinhamento de 2 MiB corretamente, ou usa o padrão de 64 KiB como o RKP tinha antes da correção (causa de crash `0xC0000005` lá)? Ver `xmem.rs` do gambiarra. |
| **0008/0012 — Heap de descritores GPU==CPU** | Quando o jogo pede um heap de descritores num endereço específico (via `__XMemAllocationHooks__` antes de `CreateDescriptorHeap`), o gambiarra devolve `GetCPUDescriptorHandleForHeapStart() == `o endereço pedido (zero-copy, GPU==CPU), ou copia? Isso é performance pura, não correção. |
| **0009 — Janela em thread dedicada** | A janela do gambiarra roda numa thread com bomba de mensagens própria, ou na thread de boot do jogo (que não tem laço de mensagens no console — risco de "Não está respondendo")? |
| **0011 — Memória crua do jogo na placa (zero-copy)** | **O mais relevante pra VRAM de 2 GB.** O pool "Game Virtual" (vértices/índices reais, medido como 100% dos acertos de `IASetVertexBuffers`/`IASetIndexBuffer`) é aberto com zero cópia no RKP (`OpenExistingHeapFromAddress` direto sobre a alocação do XMem). O gambiarra copia esse pool pra um recurso separado, ou também consegue zero-copy? Se copia, é desperdício de VRAM/banda que fazemos falta nos 2 GB da RX 550. |

### Das auditorias/revisões

| Doc | O que verificar |
|---|---|
| **heap-rastreio / validar-heap** | O RKP tem uma instrumentação (`RKP_VALIDAR_HEAP`) que confere a integridade do heap do Windows após cada chamada nossa, achando até um caso onde o próprio validador causava o crash investigado. O gambiarra tem algo equivalente, ou vale portar essa técnica de diagnóstico (não o código, a técnica)? |
| **xma2-bcpack** | Achado: em `audio.rpf`, o fluxo testado era **PCM IEEE f32 bruto**, não XMA2 de verdade — só Opus e PCM f32 são legíveis sem chave; o resto está criptografado em disco, entregue descriptografado em runtime por `acphal.dll`. O gambiarra já sabe disso / trata esse caso no caminho de áudio? |

### Dos documentos de conhecimento (Ghidra)

| Doc | O que verificar |
|---|---|
| **leonida-comparacao** (outro fork, GPL-3.0, só leitura) | 3 ideias de performance: (a) copiar dado **no lugar certo do jogo** sem esperar cópias pendentes (ataca ~90 ms/quadro medidos lá); (b) atualizar só as **páginas que realmente mudaram** (mapa de bits) em vez de varrer tudo; (c) forma "pareada" de wave64 (não se aplica à AMD, ver item 4 da Parte 1). O gambiarra já faz (a) e (b)? Isso bate direto com o achado antigo da nossa própria sessão ("memclass fase1": ~1,28 GB write-combined, recopia pesada por quadro). |
| **plano-motor-nativo** (5 causas de lentidão em DXIL emitido pro shader, achadas pelo RKP mirando NVIDIA) | Tabela de páginas de 40 bits pra endereçamento (3 acessos dependentes por leitura), `nonUniformIndex` sempre marcado, `globallycoherent` em tudo (corta cache L1), escritas de 16 bits viram atômicos de 32, barreiras de grupo em excesso por onda-64. O tradutor do `gambiarra-shader` (mira AMD, não NVIDIA) tem equivalentes desnecessários desses? Mesmo não precisando da tabela de 40 bits pra wave64 em si, pode ter outros desses 5 padrões. |
| **d3d12x-slots-inicializacao / d3d12xboxcreatedevice** (bugs de ABI corrigidos pelo RKP na implementação do MESMO D3D12.X pro MESMO jogo) | 4 bugs específicos que o RKP encontrou e corrigiu: slot errado em `CreateCommandListX` (causava `int3`); `GetResourceAllocationInfo` com argumentos trocados corrompendo a vtable; `CreatePagePoolX` nunca gravando sua saída; `Resource::GetDesc` com `RCX`/`RDX` invertidos **sobrescrevendo o próprio objeto**. Como o gambiarra implementa essas MESMAS 4 funções pro mesmo jogo, vale conferir se tem os mesmos bugs latentes (podem estar silenciosamente errados sem crashar, já que o jogo roda mesmo assim). |
| **tipos-de-memoria** (card 88-100% ocupada gastando só 50-76W de 180W — "esperando dado, não processando") | O gambiarra sofre do mesmo padrão na RX 550? Seria fácil medir (watts/ocupação já aparecem nos nossos scripts de captura). Se sim, aponta pra gargalo de banda/streaming, não de shader. |
| **rea-executavel** (15 threads fixas do jogo, hash Jenkins "um de cada vez" pro `gameconfig`, 1.324 consultas por nome batido) | Dado de conhecimento — provavelmente o gambiarra já trata certo (já roda), mas não confirmei. |

---

## PARTE 0 — ATUALIZAÇÃO 29/11: a conexão direta com o capítulo de BVH do RKP

Construí uma ferramenta que nomeia o **passe/shader** exato que escreve cada
render target com lixo (`CURRENT_PIPELINE` thread-local em `draw.rs`, lido em
`readable()`, alimentando `capture::note_target_label`). Resultado: os
buffers com NaN/Inf do speckle são escritos por **shaders de ray tracing**
(`CS_DownsampleFarDistanceTargetDepth` 99,86% NaN, `CS_GenerateRayCoords`
99,97% NaN, `CS_RayBudgeting_Fill` e `CS_RaytraceVBuffer_RayBinning_...` com
Inf) — e o log do mesmo run mostra: *"dropped 3911.0/frame without a host
pipeline: a stage of the ray-tracing structure builder, which is off"*.

**A causa é um switch que EU MESMO vinha desligando em todos os scripts de
teste** (`GAMBIARRA_BVH_BUILDER=0`, pra economizar VRAM): sem a estrutura de
aceleração (BLAS/TLAS) construída, os shaders de ray tracing **rodam mesmo
assim** e leem essa estrutura nunca escrita — lixo/NaN que se espalha pro
speckle. Teste de confirmação (religar `GAMBIARRA_BVH_BUILDER=1`) em
andamento.

**Isto é exatamente o capítulo do RKP sobre reidratação de BVH** (ver
[Tudo mapeado §9 no site](../../../../GAMBIARRA_LAUNCHER_STUDY_ACADEMY/docs/nativo/mapeado.md)):
o RKP mediu 5,5–7,4× de ganho ao descobrir que o pipeline de ray tracing é
**frágil e silencioso** — quando a estrutura de aceleração não está em dia
(lá, por repetição; aqui, por estar desligada), os consumidores não falham
visivelmente, **leem lixo e corrompem a imagem**. A lição exportável: **tratar
o estado da estrutura de RT como uma invariante que precisa de verificação
explícita** (um "a estrutura foi construída desta vez?" antes de permitir os
dispatches consumidores rodarem) — hoje o gambiarra deixa os dispatches
`CS_GenerateRayCoords` etc. rodarem incondicionalmente mesmo com o builder
desligado, só o builder em si é que vira no-op.

---

## PARTE 3 — PLANO DE IMPLEMENTAÇÃO (priorizado)

### Tier 0 — urgente, em teste agora

0. **Confirmar e consertar o gate de RT.** Teste imediato: comparar
   `GAMBIARRA_BVH_BUILDER=0` vs `=1` nos mesmos 4 shaders — se o NaN sumir com
   `=1`, a correção de curto prazo é nunca desligar o builder (aceitar o custo
   de VRAM) ou, melhor, fazer os dispatches consumidores de RT **também**
   serem pulados/neutralizados quando o builder está off (em vez de rodar
   contra uma estrutura vazia).

### Tier 1 — alto impacto, já identificado com precisão

1. **Trocar a reescrita de TLS por reserva de slot (item 6).** É a técnica que o
   próprio RKP abandonou por fragilidade. Hoje é uma varredura de 53.246
   padrões de bytes, validada manualmente uma vez contra um disassembly — um
   update do jogo que desloque esses bytes, ou um falso-positivo não
   catalogado, quebra silenciosamente. A técnica do RKP (reservar o slot 0 no
   próprio `.exe`, copiar o modelo `.tls` via callback) **não toca nenhum byte
   do jogo** e elimina a classe de risco inteira. Esforço: médio (reestrutura
   o executável principal em iniciador mínimo + DLL, como o RKP fez).
2. **Medir e, se necessário, corrigir o zero-copy do pool de vértices/índices
   (item ADR 0011).** Direto relevante pra VRAM de 2 GB: se o gambiarra está
   copiando o que poderia ser zero-copy, é memória e banda desperdiçadas
   exatamente onde mais faltam.
3. **Conferir os 4 bugs de ABI D3D12.X** (`CreateCommandListX`,
   `GetResourceAllocationInfo`, `CreatePagePoolX`, `Resource::GetDesc`) contra
   a implementação do gambiarra — são as MESMAS funções, pro MESMO jogo; um
   bug lá pode ter equivalente aqui, silencioso.

### Tier 2 — performance, bem definido

4. **As duas otimizações do Leonida** (copiar no lugar certo sem esperar voo
   pendurado; mapa de bits de páginas sujas em vez de varredura completa) —
   atacam diretamente o padrão de recopia pesada por quadro que já medimos
   nesta sessão (memclass fase1).
5. **Medir o padrão "placa ociosa, esperando dado" (50-76 W de 180 W)** — é
   uma medição de 10 minutos com as ferramentas que já temos; se confirmado,
   aponta o próximo gargalo real.
6. **Alinhamento de 2 MiB em `XMemVirtualAlloc`** quando `MEM_LARGE_PAGES`.

### Tier 3 — precisa de leitura mais funda antes de agir

7. Caminho de XMA2 (áudio) — confirmar se há o mesmo problema que motivou o
   RKP a trocar pro FFmpeg.
8. Os 5 padrões de tradução de shader ineficiente (tabela 40-bit,
   `nonUniformIndex`, `globallycoherent`, atomics de 16→32, barreiras) — exige
   olhar o DXIL/HLSL que o `gambiarra-shader` emite.
9. GFX10 tiling — conferir cobertura completa contra a `addrlib` pública.
10. Heap de descritores GPU==CPU (zero-copy) — otimização, não bug.
11. Janela em thread dedicada — conferir arquitetura atual.
12. Instrumentação de validação de heap, ao estilo `RKP_VALIDAR_HEAP`.

---

## Como isto foi feito

Cruzamento manual, item por item, entre o relatório de extração completo do
RKP-Nativo (12 ADRs + 14 auditorias + ~26 documentos de Ghidra) e buscas
diretas no código do gambiarra (`grep`/leitura de arquivo). Nenhum byte do
jogo, nenhuma linha de código de um projeto foi copiada pro outro — só a
lição/decisão foi comparada contra o comportamento observável do gambiarra.
