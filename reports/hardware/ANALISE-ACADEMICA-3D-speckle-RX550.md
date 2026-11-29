# O 3D "branco/preto" é na verdade SPECKLE de textura: análise acadêmica do bug de binding em RX 550

**Projeto:** GambiarraLauncher — camada de compatibilidade que roda a build **Xbox Series** de *Grand Theft Auto VI* (`game_scarlett_master.exe`) em GPUs sem mesh shaders.
**Placa:** AMD **Radeon RX 550** — 2 GB, GCN 4ª geração (Polaris/`gfx8`), **sem mesh shaders**, **sem Resizable BAR**, **sem ray tracing** por hardware.
**Status:** 🟡 **EM ABERTO** — causa-raiz isolada e provada por captura; correção (port de um fork) ainda não aplicada/verificada.
**Última atualização:** 28/11/2026.
**Marco desta rodada:** pela primeira vez **cheguei ao gameplay 3D real** (pico **16.813 draws/frame**) e **capturei o sintoma de verdade** — ele não é o que todos imaginavam.

---

## Resumo (abstract)

Durante semanas o sintoma foi descrito como *"o 3D fica branco, às vezes preto, não aparece nada"*. Este documento mostra, com **capturas reais dos render targets em gameplay**, que o 3D **não** sai em cor sólida: a cena do bayou **renderiza corretamente** (a geometria é perfeita — o *depth buffer* é impecável) mas é **soterrada por um ruído rainbow por-pixel** ("speckle"). Esse ruído **nasce na sombreação base** e é **leitura de memória de textura reciclada / não-enviada** — um bug de *binding* de descritores sob pressão de VRAM de 2 GB, não um bug de iluminação, tonemap ou mesh. A conclusão foi corroborada por um fork independente (`bymsec/victory-rx580`, testado em RX 580 8 GB) que descreve e corrige **exatamente** este fenômeno ("wrong-colour flicker"). Documentamos cada hipótese derrubada (barycentrics, tonemap, lux, descritor nulo), as medições que as derrubaram, e o caminho de correção.

---

## 1. Contexto de hardware: por que isto é difícil

A GambiarraLauncher **não é um emulador**: ela carrega o binário x86-64 do título, intercepta as APIs do console (D3D12.X, xgameruntime, etc.) e **traduz** os recursos/escudos para D3D12 do PC. A RX 550 impõe três limitações que a GTA VI assume existirem:

| Recurso que a GTA VI usa | RX 550 tem? | Mitigação na camada |
|---|---|---|
| **Mesh shaders** (~35% da geometria do mundo) | ❌ | Mesh program → **compute** que escreve vértices/índices num *scratch buffer*; um VS leitor desenha triangle-list. |
| **SV_Barycentrics** (hardware) | ❌ | Emulado por interpolante + `attributeAtVertex` (ver §6a). |
| **Ray tracing / RT GI** | ❌ | *Lighting stand-in* (substituto de iluminação). |
| **Resizable BAR / >2 GB VRAM** | ❌ | Janelas de memória unificada mapeadas; orçamento agressivo de texturas. |
| **GCN wave64** vs wave32 do título | — | wave32 dividido em duas metades. |

O **working set** de texturas da cidade da GTA VI é de muitos GB. Em **2 GB** de VRAM, isso é o estrangulamento central — e, como este documento prova, a origem do bug visual.

---

## 2. O sintoma reenquadrado: não é "preto", é SPECKLE

Relato do usuário (observação ao vivo): *"a gente não vê as coisas, não aparece nada, exatamente nada, fica branco às vezes preto"*. Confirmado por pergunta direta: **menus / telas 2D renderizam normais; só o 3D (gameplay) fica "branco/preto".**

A captura do **swapchain (o que chega à tela)** em gameplay real mostra a verdade:

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Present/swapchain em gameplay real — cena do bayou soterrada em speckle rainbow

A cena **está toda lá** — casas, guindaste, rua, vegetação — mas coberta por **speckle rainbow por-pixel** (magenta/ciano/verde/branco). Um observador sem ferramentas de debug descreve isso, corretamente do ponto de vista dele, como *"não aparece nada / branco / preto"*. **O renderizador funciona; o que destrói a imagem é o ruído.**

> Os menus 2D renderizam impecáveis em 4K (documentado à parte), o que já localizava o problema no caminho 3D.

---

## 3. Metodologia: como cheguei ao gameplay e capturei os alvos

### 3.1 O muro de método (por que nunca tínhamos visto isto)

Até agora os runs de diagnóstico **nunca chegavam ao gameplay**: ou travavam na tela de Termos, ou o loading nunca terminava por pressão de VRAM (paginação → ~0,1 fps). **Só o usuário** alcançava o 3D. Isto foi quebrado nesta rodada com um run limpo (`scratchpad\gp.ps1`):

- **Slate limpo** (sem processo preso segurando o lock do save — o erro `os error 32`, "arquivo já está sendo usado").
- `GAMBIARRA_RENDER_SIZE=1280x720` — reduz os render targets internos (de 4K) para caber na VRAM e o present terminar.
- `GAMBIARRA_CARD_BUFFERS=0`, `GAMBIARRA_TEXTURE_BUDGET_MB=640`, `GAMBIARRA_JOIN_LISTS=1`, `GAMBIARRA_MESH_SCRATCH_MB=128`.
- `GAMBIARRA_KEYS=...Enter...` para passar a tela de Termos.
- **Tempo longo** (deixar a paginação terminar o loading).

**Resultado:** o mundo renderizou — **pico de 16.813 draws/frame** no bayou. O muro caiu: **agora consigo testar e verificar correções sozinho**, sem depender do usuário rodar.

### 3.2 Ferramentas de captura

- **`GAMBIARRA_DUMP_TARGETS=1`** (+ `GAMBIARRA_CAPTURE=<pasta>` + `GAMBIARRA_CAPTURE_WORLD=1`): no primeiro frame com ≥500 draws, salva **todos os render targets** como PNG via *readback real da textura* (não é artefato do dump — lê o conteúdo verdadeiro na GPU).
- **`GAMBIARRA_LIGHT_PROBE=<csv>` + `_LUX=1` + `GAMBIARRA_FORCE_LUX=<v>`**: sonda, por quadro, os programas de exposição/lux do título (ver §6c).

Os PNG nomeiam `frame-<N>-<idx>-0x<addr>-<WxH>-f<fmt>.png`, onde `idx` é a ordem de escrita no frame e `fmt` o código DXGI do formato.

**Legenda de formatos:** `f19` = depth; `f10` = `R16G16B16A16_FLOAT` (HDR); `f24` = `R10G10B10A2_UNORM`; `f28` = `R8G8B8A8_UNORM`; `f87` = `B8G8R8A8_UNORM` (swapchain).

---

## 4. Evidência por render target (gameplay real, bayou)

### 4.1 Depth (f19) — LIMPO

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Depth buffer — grayscale impecável da cena

Grayscale **perfeito**: casas, deck, árvores, corrimão do dock, gradientes suaves, **zero speckle**. **Prova definitiva: a geometria e as posições estão corretas.** O mesh emulado funciona; o `SV_Position` sai certo. Qualquer teoria que culpe mesh/geometria morre aqui.

### 4.2 HDR (f10) — quase-preto, mas limpo

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** HDR quase-preto com silhuetas

O buffer HDR linear parece quase preto (valores lineares baixos renderizam escuro na tela), mas dá para ver **silhuetas limpas** de casas/guindaste. **Sem speckle aqui.** (Importante para §6c: a cena **não** está genuinamente apagada — ver a medição de luminância.)

### 4.3 Cor exibível (f24 / f28) — cena + speckle

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Color 10-bit (f24) — cena legível com speckle leve

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Color f28 exibível

O buffer de cor de 10 bits mostra a cena **bem legível** (casas, cerca, vegetação) com speckle **leve** e um leve tom esverdeado. O speckle **existe aqui** e **piora** até o present final (§4.5).

### 4.4 O PRIMEIRO alvo de cor (idx 09) — speckle já na base

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Primeiro alvo de cor do frame — já cheio de speckle vermelho/magenta

Este é o **primeiro** alvo de cor escrito no frame (idx 09). Ele **já sai com speckle pesado** (predominante vermelho/magenta). **Conclusão crucial: o speckle NASCE na sombreação base** — não é adicionado só por um passe de post (FSR/tonemap). O que polui já está no primeiro `float4` de cor que o pixel shader escreve.

### 4.5 Síntese dos alvos

| Alvo | Formato | Estado | Significado |
|---|---|---|---|
| Depth | f19 | **Limpo** | Geometria/posições perfeitas |
| HDR | f10 | Quase-preto, **limpo** | Cena existe; luz linear baixa, sem ruído |
| 1ª cor (idx 09) | f28 | **Speckle pesado** | Ruído nasce na sombreação base |
| Cor 10-bit | f24 | Cena + speckle leve | Ruído presente, intermediário |
| Present | f87 | Cena + **speckle pesado** | Ruído amplificado até a tela |

O speckle é **uniforme por toda a tela, inclusive no céu** — pista que será decisiva (§7).

---

## 5. Medições do probe de exposição/lux (gameplay real)

CSV do `GAMBIARRA_LIGHT_PROBE` (colunas relevantes), dois runs independentes em gameplay:

| frame | avg (lum. média da cena) | exp (exposição) | lux (fator nativo) | in2 (faixa de lum.) |
|---|---|---|---|---|
| baseline f0 | 0.42 | — | **0.00000** | 3.81 |
| baseline f1 | 0.48 | 1.02 | **0.00000** | 3.19 |
| run B f2 | 0.30 | 1.57 | **0.00000** | 3.43 |
| run B f4 | 0.35 | 1.57 | **0.00000** | 3.86 |

Dois fatos saem daqui, e ambos **derrubam hipóteses** (§6c):

1. O **fator de lux nativo** (`ComputeLuxCompressionInfo`) é **0.00000** — confirmado **duas vezes** em gameplay real.
2. **MAS** a **luminância média da cena é ~0,3–0,5** e a **exposição é ~1,5** (modesta). Ou seja: a cena está **normalmente iluminada** e a exposição **não** está amplificando um buffer apagado.

---

## 6. "O que imaginávamos que era" × "o que de fato é"

| Hipótese | Imaginávamos | Prova / medição | Veredito |
|---|---|---|---|
| **a. Mesh / barycentrics** | "o preto é emulação de mesh" | Depth limpo + matemática do `mesh_reader.rs` correta | ❌ Descartado |
| **b. Tonemap / composite** | `saturate` estoura HDR → branco | `compose.rs` é "over" premultiplicado correto; medição derruba | ❌ Descartado |
| **c. Lux / exposição** | fator 0 × luz = preto | fator=0 **sim**, mas lum. média ~0,3 e exp ~1,5 | ❌ Descartado como causa do speckle |
| **d. Descritor nulo** | slot nulo = textura preta/branca | view indices são *clamped to the null slot* → lê **0** (limpo) | ❌ Descartado |
| **e. VRAM "loading não termina"** | a VRAM trava o loading | a VRAM **é** o gatilho, mas por **leitura de lixo** (§7) | 🔁 Reenquadrado |
| **f. Textura reciclada/não-enviada** | — | §4.4 + 428–500 texturas "waiting for memory" + fork confirma | ✅ **Causa-raiz** |

### 6a. mesh_reader.rs: a matemática barycentric está CORRETA

A emulação de `SV_Barycentrics` (hardware que a RX 550 não tem) usa o truque padrão dos **três vetores-base**. Em cada vértice (canto `c ∈ {0,1,2}`), o VS leitor emite:

```
w0 = (1 - c)(2 - c) / 2
w1 = c(2 - c)
w2 = c(c - 1) / 2
```

Avaliando nos cantos:

| canto c | (w0, w1, w2) |
|---|---|
| 0 | (1, 0, 0) |
| 1 | (0, 1, 0) |
| 2 | (0, 0, 1) |

Como `(w0,w1,w2)` são emitidos em **três colunas separadas** de um interpolante, o rasterizador interpola cada componente independentemente e **reconstrói `(λ0, λ1, λ2)` verdadeiros** no interior do triângulo — exatamente como o hardware. **Não** há colapso de informação 2D→1D (essa foi uma suspeita, refutada pela leitura do código). Os inputs flat por canto `NAME_BV{k}` (emulando `attributeAtVertex`) leem o canto `k` **igual nos três vértices** → constante no triângulo → corretos.

Somado ao **depth limpo**, isto encerra a hipótese de mesh/barycentrics. (Observação histórica: a emulação de barycentrics **foi** necessária e resolveu 390 recusas de PSO por `E_INVALIDARG`; ela está certa — só não é a fonte do *speckle*.)

### 6b. tonemap / composite: compose.rs está correto

O passe final (`crates/gambiarra-gpu/src/compose.rs`) compõe dois planos (cena + interface) do jeito do console:

```hlsl
float4 s = scene.SampleLevel(smooth_, v.uv, 0);
float4 o = over.SampleLevel(smooth_, v.uv, 0);
return float4(saturate(o.rgb + s.rgb * (1 - saturate(o.a))), 1);
```

É um "over" premultiplicado **padrão e correto**. A suspeita de que o `saturate` estouraria um plano de cena HDR para branco foi **derrubada** pela medição de §5 (a cena está em faixa normal, exp ~1,5). Logo, o composite não é o culpado.

### 6c. lux / exposição: medido, e não é a causa

O `ComputeLuxCompressionInfo` do título devolve um **fator** que multiplica a luz do quadro seguinte. Medimos **fator = 0** — o que *sugeria* "× 0 = preto". Porém:

- A **luminância média** da cena é ~0,3–0,5 (não zero) e a **exposição ~1,5** (não extrema) → **não** há amplificação de preto.
- O override `GAMBIARRA_FORCE_LUX` (auto-exposição adaptativa) **não** removeu o speckle quando testado em gameplay.
- O teste `GAMBIARRA_SHOW_AFTER=1` (§7) também **não** mudou nada.

Portanto, exposição/lux **não** é a causa do speckle. (O fator 0 nativo é um fenômeno real e separado, provavelmente ligado à GI/RT ausente, mas não é o que polui a imagem.)

> Shader do override (para referência), que escreve sobre a saída do lux:
> ```hlsl
> if (force_on != 0) {
>     float4 inp = input.Load(int3(0,0,0));
>     float lum = max(max(inp.x, inp.y), max(inp.z, inp.w));
>     float v = (lum > 1e-4) ? (force_value / lum) : force_value;
>     v = clamp(v, 1e-3, 4.0);
>     output.Store4(0, asuint(float4(v, 1.0/v, v, 1.0/v)));
> }
> ```

### 6d. descritor nulo: lê 0, não lixo

O log confirma: *"view indices are clamped to the null slot at the end"*. Leituras de índice **fora de range** vão para o slot nulo e retornam **0** (preto limpo) — não geram speckle. Os "261 avisos de slot nulo" não são a fonte do ruído.

---

## 7. Causa-raiz: textura lida como memória reciclada/não-enviada

**A evidência converge:**

1. O speckle **nasce na sombreação base** (§4.4, idx 09 já poluído).
2. É **uniforme por toda a tela, inclusive o céu** — se fosse textura de material só nas superfícies, o céu estaria limpo; mas o **céu também amostra** uma textura (skybox/cubemap), então "até o céu" é consistente com **amostragem de textura com lixo**.
3. O log mostra **428–500 texturas "waiting for their memory"** (nunca enviadas) no exato frame com speckle.
4. O teste **`GAMBIARRA_SHOW_AFTER=1` NÃO mudou nada:**

> **Captura local (nao incluida no repositorio por politica de ativos, ver docs/asset-policy.md):** Present com SHOW_AFTER=1 — idêntico ao baseline

`show_after` troca a textura por um **cinza neutro** até o upload terminar — **mas só no caminho "title slot"**. O fato de **não** mudar prova que o caminho responsável é **outro**: o **PLACED / BINDLESS** (texturas escolhidas por **índice**), que a GTA VI usa para praticamente todos os materiais e que o `show_after` **não cobre**.

**Mecanismo:** com a VRAM de 2 GB no limite, texturas **placed/bindless** ou (a) ainda **não foram enviadas** (upload pendente) ou (b) foram **despejadas** e sua memória **reciclada**; os shaders ainda as amostram por índice e leem **"recycled placement-heap bytes" (lixo)** → **speckle rainbow**. É um **bug de binding**, disparado pela pressão de VRAM — não iluminação, não tonemap, não mesh.

---

## 8. "Bug no binding": o mecanismo de descritores do gambiarra

Arquivo central: `crates/gambiarra-gpu/src/descriptor/host.rs`.

- **`neutral()`** — uma textura cinza 1×1 (bytes `0x80`), usada *"no place of one that is not there yet"* (no lugar de uma que ainda não chegou).
- **`show_after()`** — (`GAMBIARRA_SHOW_AFTER=1`, **DESLIGADO por padrão**): faz uma **title slot** mostrar o cinza neutro até a submissão com o upload terminar. Sem ele, a textura é *"shown at once"* e **lida enquanto ainda sobe** = lixo. **Porém** só cobre o caminho "title slot".
- **"textures picked by index" / `TextureQueue`** — o caminho **bindless/placed**: *"waiting for their memory (looked at, never uploaded)"*. Uma slot cujo índice aponta para uma textura sem host copy mostra *"view left null until the texture is first used"*, mas sob reciclagem de memória pode expor **bytes antigos**. **É aqui que o speckle entra.**

---

## 9. O fork de referência: `github.com/bymsec/victory-rx580`

Fork independente do VIctory (mesma base), **branch `rx580-main-fps`, GPL-3.0**, descrição: *"VIctory fork that runs the game on GPUs without mesh shaders, tested on RX 580 8 GB"*. Status deles: experimental, ~**2 fps** na cidade, resíduo visual **"pink or purple vegetation"** (exatamente o magenta residual do nosso speckle, só que muito menor por terem 8 GB). Ele **descreve e corrige o nosso bug**.

Mapeamento sintoma → correção (com os commits exatos):

| Nosso sintoma | O fork chama de | Commit | O que faz |
|---|---|---|---|
| Speckle de textura não-enviada | — | **`eef9f95a`** | *stamp placed rebound & new un-uploaded textures for `bindless::uploads`* → envia a textura **antes** da submissão, em vez de expor "recycled placement-heap bytes". |
| Despejo de textura on-screen | "wrong-colour flicker" | **`9de3b851`** | **`evict_floor`** (piso de recência, default 8): nunca despeja textura usada nos últimos 8 frames; se tudo é recente e ainda acima do budget, **para de despejar** e deixa o WDDM paginar para a shared memory. |
| Pressão de VRAM | — | **`8b616652`** | **`tex_cap`**: limita o tamanho de texturas BC sob pressão (ajuda 2 GB). |

Outros itens relevantes do fork: **"Lighting stand-in"** para a GI por RT ausente; **"no `SV_Barycentrics` path"** (eles evitam; nós emulamos — ambos válidos); **wave32 → duas metades em wave64**; **skip-list** de pipelines que crasham o compilador AMD e tolerância a crash de compilador.

> Comentário literal do fork (prova da causa): *"...rather than thrashing live on-screen textures and **blanking their descriptor heap slots**"* e *"...instead of **exposing recycled placement-heap bytes**"*.

---

## 10. Avanços / o que JÁ funciona

- ✅ **Barycentrics emulados** — 0 recusas de PSO (antes: 390 `E_INVALIDARG`).
- ✅ **Crash de `Close()`/OOM** resolvido com `GAMBIARRA_JOIN_LISTS=1` (jogo estável até gameplay).
- ✅ **Cheguei ao gameplay 3D real** (16.813 draws) — o muro de método caiu.
- ✅ **Pipeline de captura/diagnóstico** funcionando (dump de alvos por readback real + probe de lux CSV).
- ✅ **Redução de VRAM** (render 720p, `CARD_BUFFERS=0`, budget de textura) — permite o present terminar.
- ✅ **Depth/geometria perfeitos** — a parte difícil (mesh sem mesh shaders) está certa.

---

## 11. O que FALTA para resolver

O fork divergiu da nossa base (não temos `bindless.rs`; nossa eviction é `resource::let_go_idle` com `IDLE_FRAMES=4`, sem `choose_with_floor`), então é **port por princípio, não patch direto**:

1. **Não expor texturas placed/bindless não-enviadas:** mostrar o `neutral()` cinza **nesse caminho** (não só no title-slot), **ou** forçar o upload antes do uso (equivalente ao `stamp` + `bindless::uploads` do commit `eef9f95a`).
2. **Piso de recência na eviction** (equivalente a `evict_floor`): nunca despejar textura usada nos últimos N frames; parar de despejar quando tudo for recente e deixar o WDDM paginar.
3. **Cap de BC sob pressão** (equivalente a `tex_cap`) para aliviar os 2 GB.
4. **Rebuild** (`--profile diag --features diagnostics`) + **rodar gameplay** (`gp.ps1`) + **verificar o speckle sumir** (comparar o present com o baseline deste documento).
5. Possivelmente **portar/reforçar o lighting stand-in** (para o fator de lux nativo = 0 / GI ausente), se após 1–3 a cena ficar correta mas escura.

**Critério de "resolvido":** o swapchain (f87) em gameplay mostrar a cena **sem** o speckle rainbow — comparável à nitidez do depth/HDR deste documento.

---

## 12. Log cronológico desta investigação

1. Reli `mesh_reader.rs` e **provei** a matemática barycentric correta (3 vetores-base) → descartei mesh como fonte do ruído.
2. Caracterizei dumps antigos: achei só menus (runs presos na tela de Termos por lock de save).
3. Reli `compose.rs` → composite premultiplicado **correto**; suspeita de `saturate`→branco anotada.
4. Reli `lightprobe.rs` → entendi o probe/override de lux; notei que `show_after` existe e está **off**.
5. Constatei o **muro de VRAM**; reavaliei: 1925 MB cabem em 2048 físicos (budget 1682 é recomendação, não limite).
6. **Lancei run limpo e longo** (`gp.ps1`) mirando gameplay + captura total.
7. **Cheguei ao gameplay** (16.813 draws) e **dumpei todos os alvos** no frame 2454.
8. Vi: **depth limpo**, **HDR quase-preto limpo**, **cor + speckle**, **present + speckle pesado**. Enviei as imagens ao usuário.
9. Li o CSV do lux: **fator nativo = 0**, **lum média ~0,3**, **exp ~1,5** → exposição **não** é amplificação.
10. Examinei o fork `bymsec/victory-rx580`: README + árvore + **commits** → mapeei os fixes (eef9f95a, 9de3b851, 8b616652) e a causa ("wrong-colour flicker" = recycled placement-heap bytes).
11. Confirmei que **meu código já tem `neutral()` + `show_after`**, só **desligado** → **teste de custo zero**.
12. **Testei `GAMBIARRA_SHOW_AFTER=1`** → present **idêntico** ao baseline (teste **negativo**, mas informativo): o caminho culpado é **placed/bindless**, não title-slot.
13. Vi o **primeiro** alvo de cor (idx 09) **já com speckle** → ruído **nasce na base**.
14. Consolidei a causa-raiz e este documento.

---

## 13. Apêndice

### 13.1 Variáveis de ambiente usadas

| Var | Papel |
|---|---|
| `GAMBIARRA_RENDER_SIZE=1280x720` | Tamanho de render interno (reduz VRAM) |
| `GAMBIARRA_CARD_BUFFERS=0` | Desliga buffers de card (VRAM) |
| `GAMBIARRA_TEXTURE_BUDGET_MB=640` | Orçamento de textura |
| `GAMBIARRA_JOIN_LISTS=1` | Coalesce listas (evita OOM no `Close()`) |
| `GAMBIARRA_MESH_SCRATCH_MB=128` | Scratch da emulação de mesh |
| `GAMBIARRA_DUMP_TARGETS=1` | Dump de todos os render targets (readback real) |
| `GAMBIARRA_CAPTURE=<pasta>` / `_WORLD=1` | Captura de present / frames do mundo |
| `GAMBIARRA_LIGHT_PROBE=<csv>` / `_LUX=1` | Sonda de exposição/lux por quadro |
| `GAMBIARRA_FORCE_LUX=<v>` | Override do fator de lux (auto-exposição) |
| `GAMBIARRA_SHOW_AFTER=1` | Mostra cinza neutro até o upload (só title-slot) |
| `GAMBIARRA_KEYS=...` | Teclas automáticas (passar Termos) |

### 13.2 Arquivos de código relevantes

- `crates/gambiarra-shader/src/emit/mesh_reader.rs` — VS leitor do mesh; pesos barycentric (§6a).
- `crates/gambiarra-shader/src/emit/lower.rs` — emissão de barycentrics/inputs flat.
- `crates/gambiarra-gpu/src/compose.rs` — composite final (§6b).
- `crates/gambiarra-gpu/src/lightprobe.rs` — probe/override de lux (§6c).
- `crates/gambiarra-gpu/src/descriptor/host.rs` — `neutral()`, `show_after`, texturas por índice (§8).
- `crates/gambiarra-gpu/src/resource.rs` — `let_go_idle` (eviction; alvo do port do §11).

### 13.3 Crédito

Correções e diagnóstico cruzados com o fork **`bymsec/victory-rx580`** (GPL-3.0-or-later), baseado no **VIctory** de Marvisak e contribuidores. Este projeto é GPL-3.0; o port das ideias mantém o crédito.

---

*Documento vivo. Próxima atualização quando o port do §11 for aplicado e o speckle verificado como resolvido (comparação do swapchain f87 antes/depois).*
