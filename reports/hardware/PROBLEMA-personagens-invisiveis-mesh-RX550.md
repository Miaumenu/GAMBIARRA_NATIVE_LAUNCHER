# PROBLEMA CENTRAL: personagens/geometria invisíveis na RX 550 — documento de trabalho

**Status:** CAUSA RESOLVIDA no nível de pipeline (28/11) — recusas de PSO mesh **390 → 0** com a emulação de barycentrics (partes 1+2). Confirmação visual da cena com personagens em andamento. Este é o documento vivo.
**Última atualização:** 28/11/2026.
**Máquina de referência:** Radeon RX 550 (GCN 4), 2 GB, wave64, SM 6.5, **sem mesh shaders**, sem ReBAR.
**Título:** GTA VI Xbox Series, versão 1.0.2.1, via GambiarraLauncher.

> Regra deste doc: toda afirmação vem marcada como **FATO (medido)**, **HIPÓTESE** ou **DESCARTADO**. Nada de "achismo" sem etiqueta. Quando algo for testado, mover para a tabela de histórico com o resultado.

---

## 1. O problema, em uma frase

Em gameplay, **o mundo/cenário e a interface aparecem, mas os personagens (e boa parte da geometria) ficam invisíveis**. Não é tela preta geral, não é portão de menu, não é exposição. É **geometria que não é desenhada**.

**Correção de rota importante (28/11):** passamos muito tempo tratando "tela preta" como se fosse um problema só. Na verdade são **DOIS problemas distintos** que foram confundidos:

| | Problema A — EXPOSIÇÃO (lux) | Problema B — GEOMETRIA (mesh) ← **ESTE DOC** |
|---|---|---|
| Sintoma | cena toda escurece para preto | personagens/objetos somem, resto aparece |
| Causa | `ComputeLuxCompressionInfo` emite fator 0 | ~390 PSOs mesh/quadro recusados (E_INVALIDARG) |
| Estado | **entendido**; `FORCE_LUX=0.05` dá imagem correta | **EM ABERTO** |
| Doc | `estudo-academico-cutscene-preta-fator-lux-2026-11-28.md` | este |

Não misturar os dois de novo. O teste que separa: com `GAMBIARRA_FORCE_LUX=0.05` a exposição fica correta (menus e arte de carregamento renderizam lindos — ver capturas); se ainda falta geometria, é o Problema B.

---

## 2. Diagnóstico atual (FATO, medido em 28/11)

### 2.1 O renderizador funciona
Capturei (`GAMBIARRA_CAPTURE`) e **olhei** os PNG: tela de carregamento (mural flamingo/BIRRA STRONZO), menu "TERMINAR DE CONFIGURAR?", tela de Termos da Rockstar — **todas renderizam corretas e bem expostas** com `FORCE_LUX=0.05`. Logo, o pipeline base (translate → host D3D12) funciona.

### 2.2 A causa dos invisíveis: PSOs mesh recusados
No log de gameplay (run com ~5400 draws/quadro):

```
host pipeline refused (mesh drawn) error=Parâmetro incorreto. (0x80070057)
  shaders=[mesh 896b0f4107ce3dbf, pixel 41d854e1f62a9f0d]
  depth_bounds=false conservative=0 forced_samples=0 samples=1
  targets=1 formats=[DXGI_FORMAT(10)] dsv=20
```

- `0x80070057` = **E_INVALIDARG** ("Parâmetro incorreto").
- Contagem num run: **447 recusas de criação de PSO** — **390 mesh+pixel**, 52 vertex+pixel, 5 compute.
- "(mesh drawn)" = a parte compute da malha **rodou** (vértices computados), mas o **PSO gráfico que DESENHA os triângulos foi recusado** → a malha não aparece.
- Formatos variam entre as recusas (RT `R16G16B16A16_FLOAT`=10, `R32_FLOAT`=41; DSV `D32_FLOAT_S8X24`=20, `D16_UNORM`=55) → **não é um formato único**.

### 2.3 Por que a RX 550 depende disso
O tradutor converte **100%** dos shaders (26.084/26.084, incl. **8.765/8.765 mesh**) para DXIL — **não é o gargalo** (ver [[gambiarra-shader-blockers]]). Mas a RX 550 tem **`MeshShaderTier: NOT_SUPPORTED`**. Como ~35% dos shaders do título são mesh, **tudo** passa pela nossa **emulação de mesh**:

> `crates/gambiarra-gpu/src/pipeline/host.rs::emulated_mesh` (linha ~1217): roda o mesh como **compute** (escreve vértices/primitivas num buffer), depois monta um **PSO gráfico** que desenha triângulos com um **VS gerado** (`mesh_reader_vs`) + o **pixel shader do título**.

É esse PSO gráfico (o segundo) que é recusado 390×/quadro.

### 2.4 CAUSA RAIZ — CONFIRMADA (FATO, 28/11): `SV_Barycentrics`
Instrumentei `mesh_reader.rs::build` com `GAMBIARRA_MESH_SIG=1` (loga toda entrada do PS e marca as que não recebem saída do VS). Resultado de um run:

- **390 entradas `SV_Barycentrics` (kind=28, cols=3, comp=9, `row=None`) DROPPED** = **exatamente 390 recusas de PSO mesh.** Correlação **1:1**.
- (181 `SV_IsFrontFace` também DROPPED, mas são geradas pelo rasterizador — não causam recusa.)

`row=None` ⇒ `SV_Barycentrics` é um **valor gerado pelo hardware** (coordenadas baricêntricas do pixel no triângulo, SM6.1). Para o PSO ser válido o host precisa de `D3D12_FEATURE_D3D12_OPTIONS3.BarycentricsSupported`. Se o hardware suportasse, o PSO passaria **sem** o VS fornecer nada. Como **todos** os 390 recusados leem `SV_Barycentrics` e são recusados com E_INVALIDARG, **a RX 550 (GCN4/Polaris) NÃO suporta barycentrics** — buraco de hardware, igual aos mesh shaders.

**Conclusão:** os pixel shaders de material do título leem `SV_Barycentrics`; a RX 550 não tem; o host recusa esses PSOs; a geometria (personagens/materiais detalhados) é computada mas **não desenhada** → invisível.

**Isto NÃO é um bug de casamento de assinatura.** `mesh_reader_vs` está certo em não emitir um valor de sistema. O que falta é **emular barycentrics** (ver §4).

---

## 3. O que JÁ fizemos e o que NÃO deu certo (para não repetir)

| # | Tentativa | Resultado | Onde |
|---|---|---|---|
| 1 | **wave32 em host wave64** (`HOST_MIN_WAVE`/`set_host_min_wave`) | Reduziu recusas **298→2 OFFLINE**; **vive na árvore**. MAS no runtime ainda há 390/quadro (depende do estado de render em tempo real, não só do bytecode). Nunca confirmado em 2ª máquina. | `emit/lower.rs`, `host.rs` |
| 2 | **`GAMBIARRA_MERGE_WAVE32`** (2 grupos wave32 por onda 64) | Implementado, **validado correto**, mas **2–3× PIOR** nos gathers na RX 550 (o console escalariza a varredura de luzes por tile). **DESLIGADO.** Não ressuscitar. | estudo AMD §16 |
| 3 | Teoria **ES-GS dividido** | **DESCARTADO** — Es e Gs declaram layouts idênticos. | [[gambiarra-shader-blockers]] |
| 4 | Teoria **"+8 do Gs errado"** | **DESCARTADO** — Ms e Es resolvem centenas de milhares de endereços COM o +8. | idem |
| 5 | **Caminho MEMORY p/ estágio Gs** | Funcionou: 196 `GS_VoxelizeGeneric` passaram a traduzir. | `emit/resource.rs` |
| 6 | **Auto-exposição** (`PS_CalculateExposure`/`CLAMP_EXPOSURE`) como causa do preto | **Enfraquecida/descartada** como causa — luminância medida estava sã (~1,9). É o Problema A (lux), não este. | `host.rs` |
| 7 | **Light probe + `FORCE_LUX`** (lux) | Resolveu o entendimento do **Problema A**; `0.05` dá exposição correta. Não toca no Problema B. | `lightprobe.rs` |
| 8 | **5 programas de compute** `a descriptor read only as data` | **EM ABERTO** (sonda `GAMBIARRA_DESC_WHY=1`). | `emit/lower.rs:6793` |

**Regra tirada disso:** medir shader offline com `translate --list "<dump>/shaders.rpf"` mede o **bytecode**, não o **PSO em runtime**. As 390 recusas só aparecem **rodando**, porque dependem do estado gráfico (formatos de RT/DSV, blend, assinatura do PS do quadro). Então este problema **tem que ser medido rodando, com a debug layer**.

---

## 4. PLANO DE ATAQUE — EMULAR BARYCENTRICS

> **PROGRESSO (28/11 noite).** Parte 1 FEITA e commitada (`f7ea89a`): `with_barycentrics_as_interpolant` + `barycentric()` emite o interpolante `BARYCENTRIC`; `mesh_reader` o preenche por canto; `emulated_mesh` usa `translated_bary()`. Medido: **0 `SV_Barycentrics`, 197 `BARYCENTRIC`** na assinatura — a parte 1 funciona. MAS as recusas ficaram em **390→389**: os 390 shaders usam o caminho **`per_vertex`/`attributeAtVertex`** (leem P0, P1−P0, P2−P0 por vértice), que emite o op `attributeAtVertex` de hardware **e** declara o feature de barycentrics no DXIL em **`lower.rs:11381`** (além do `3180` que já tratei). É tudo-ou-nada: sem emular o `attributeAtVertex`, nenhum passa. **PARTE 2 (a fazer):** no mesh emulado o VS leitor tem as 3 vértices da primitiva no buffer — exportá-las como atributos *flat* e reescrever cada `attributeAtVertex(row, vértice)` para ler o flat correspondente; aí o DXIL não declara barycentrics e o PSO é aceito. Ver `lower.rs` em `Eval::Weights`/`per_vertex`/`attributeAtVertex` (11134–11391).



Como a RX 550 não gera `SV_Barycentrics`, e nós **já controlamos** o VS do caminho de mesh emulado (e sabemos o canto de cada vértice: `corner = id % 3`, ver `mesh_reader.rs`), dá para **emular** barycentrics: o VS emite as coordenadas como um interpolante normal e o PS passa a lê-las desse registro em vez do valor de sistema.

### Passo 1 — VS emite barycentrics (`mesh_reader.rs`)
Quando o PS tiver uma entrada `SV_Barycentrics` (kind=28, row=None), acrescentar uma **saída de VS** `float3` num registro livre, com interpolação **noperspective** (ou a que o PS pedir), valendo `(1,0,0)`/`(0,1,0)`/`(0,0,1)` conforme `corner`. O `build` já tem `corner` calculado.

### Passo 2 — Redirecionar a leitura do PS
No lower do pixel shader (`crates/gambiarra-shader/src/emit/`), trocar a entrada de sistema `SV_Barycentrics` por uma **entrada normal** no mesmo registro do Passo 1, e fazer os `loadInput` do baricêntrico lerem desse registro. Assim a ISG1 do PS deixa de exigir hardware barycentrics e passa a casar com a OSG do VS → PSO aceito.

### Passo 3 — Medir
Contar `host pipeline refused` no log. Alvo: **de ~390/quadro para ~0**. Capturar e **olhar** uma cena 3D: personagens/geometria devem aparecer.

### Passo 4 — Verificação visual na cena de personagens
Meus runs automáticos ficam presos em telas estáticas (auto-nav por Enter não dirige o jogo; o save do usuário leva ao gameplay). Opções: (a) `GAMBIARRA_KBM_GTA` do fork; (b) o usuário leva o jogo à cena e eu capturo; (c) um save já em gameplay 3D.

### Como o diagnóstico foi obtido (reutilizável)
`GAMBIARRA_MESH_SIG=1` (em `mesh_reader.rs::build`) loga `MESH_SIG ps_input ... kept|DROPPED`. `Select-String 'MESH_SIG.*DROPPED'` agrupado dá os valores de sistema que o VS não fornece. Foi assim que `SV_Barycentrics` apareceu 1:1 com as recusas.

### Levers de diagnóstico disponíveis
- `GAMBIARRA_D3D12_DEBUG=1` — debug layer (motivo exato dos PSOs).
- `GAMBIARRA_MESH_TEST=skip` — desliga todo mesh (isola o que é mesh do que não é).
- `GAMBIARRA_MESH_TEST=keep:<hex>` — só certos pipelines mesh (isolar um culpado).
- `GAMBIARRA_DESC_WHY=1` — por que um descriptor é recusado.
- `GAMBIARRA_CAPTURE=<pasta>` + `GAMBIARRA_CAPTURE_WORLD=1` — PNGs (power-of-two + 1º quadro ≥500 draws).

---

## 5. Perguntas em aberto

1. O motivo exato do E_INVALIDARG (Passo 0) — assinatura, formato de RT, ou flag?
2. As 52 recusas **vertex+pixel** (não-mesh) têm a MESMA causa de assinatura, ou outra?
3. Os 5 **compute** recusados (`068c90badc86f1fd`, `b1317a69b11072be`, …) são da mesma família? Ligam aos "5 programas a descriptor read only as data"?
4. Alguns mesh+pixel são emulados COM sucesso (`host mesh pipeline, emulated`). **Qual a diferença** entre os que passam e os 390 que falham? (comparar a ISG1 de um que passa vs. um que falha é o atalho para o fix.)

---

## 6. Como reproduzir / medir (resumo)

```powershell
# build diag
cargo build --profile diag -p gambiarra-cli --features diagnostics
# rodar o título (o run.ps1 do scratchpad faz isso + amostra GPU)
#   env úteis: GAMBIARRA_FORCE_LUX=0.05 ; GAMBIARRA_D3D12_DEBUG=1 ;
#              GAMBIARRA_CAPTURE=<pasta> ; GAMBIARRA_CAPTURE_WORLD=1
# contar recusas:
#   Select-String -Path <log> -Pattern 'host pipeline refused'
```

## 7. Índice de evidência (28/11)

- Capturas que provam o renderizador OK: `scratchpad/cap_lux05/frame-992.png` (arte), `frame-4000.png` (menu); `cap_world/frame-2944.png` (Termos).
- Log com as 447 recusas: `scratchpad/capworld.log` (`host pipeline refused`).
- Dispatches com SRV `dim 1` (buffer) f0: `scratchpad/cap_world/before-world-ops.txt`.
- Problema A (lux): `reports/hardware/estudo-academico-cutscene-preta-fator-lux-2026-11-28.md`.
- Comparação do fork: `reports/hardware/comparacao-belobug-a-publier-2026-11-28.md`.
- Memórias: [[gambiarra-shader-blockers]], [[gambiarra-boot-progress]], [[gambiarra-cutscene-preta-lux]], [[gambiarra-fps-breakdown-minimum]].
