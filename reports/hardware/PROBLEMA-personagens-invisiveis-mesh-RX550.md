# PROBLEMA CENTRAL: personagens/geometria invisíveis na RX 550 — documento de trabalho

**Status:** EM ABERTO. Este é o documento vivo onde vamos moer o problema até resolver.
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

### 2.4 A hipótese de 1ª ordem (a investigar com prova)
**HIPÓTESE (forte):** o VS gerado `mesh_reader_vs` (`crates/gambiarra-shader/src/emit/mesh_reader.rs`) monta sua **assinatura de saída** para casar, registrador a registrador, com a **assinatura de entrada (ISG1) do pixel shader**. Para materiais complexos (personagens: pele, cabelo, pano, múltiplos UVs/cores), esse casamento **falha** — alguma entrada do PS não é produzida pelo VS com o mesmo semantic/registro/contagem de componentes/modo de interpolação → `CreateGraphicsPipelineState` devolve E_INVALIDARG.

**Por que ainda não é FATO:** a **debug layer do D3D12 estava DESLIGADA** no run, então `host.log_messages()` não teve o detalhe. O motivo exato (qual registro/semantic) sai com `GAMBIARRA_D3D12_DEBUG=1`.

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

## 4. PLANO DE ATAQUE (a trabalhar por tempo)

### Passo 0 — Capturar o motivo EXATO (próxima ação)
```powershell
# run curto (~90s) só até as primeiras recusas de mesh, com a debug layer ligada
$env:GAMBIARRA_D3D12_DEBUG = "1"
# + FORCE_LUX=0.05, CAPTURE opcional
```
Ler no log as linhas que a debug layer injeta logo após `host pipeline refused (mesh drawn)` — ela nomeia **qual entrada do pixel shader** o VS não fornece (semantic/registro), ou qual campo do PSO é inválido. **Isso vira FATO e aponta o fix.**

### Passo 1 — Consertar `mesh_reader_vs`
Conforme o motivo do Passo 0, ajustar `crates/gambiarra-shader/src/emit/mesh_reader.rs::build` para que a assinatura de saída do VS **bata exatamente** com a ISG1 de **todo** pixel shader: todos os semantics (incl. `SV_*`), registros, contagem de colunas, e **modo de interpolação**. Candidatos conhecidos a falha:
- entradas do PS com `kind` fora de `{0,3,6,7}` (hoje filtradas na linha ~57) — pode faltar algum tipo (p.ex. `SV_RenderTargetArrayIndex`, `SV_ViewID`, `SV_PrimitiveID`, barycentrics).
- colunas/máscara de uso (`usage`) não batendo.
- modo de interpolação (`linear`, `nointerpolation`, `centroid`, `sample`) ausente no VS gerado.

### Passo 2 — Medir a queda das recusas
Rodar de novo e contar `host pipeline refused` no log. Alvo: **de ~390/quadro para ~0**. Capturar e **olhar** uma cena 3D: os personagens/geometria devem aparecer.

### Passo 3 — Chegar à cena de personagens para verificação visual
Meus runs automáticos ficam presos em telas estáticas (auto-nav por Enter não dirige o jogo; o save do usuário leva ao gameplay). Opções: (a) `GAMBIARRA_KBM_GTA` do fork (teclado+mouse natural) para dirigir; (b) o usuário leva o jogo à cena e eu capturo; (c) carregar um save que já esteja em gameplay 3D.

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
