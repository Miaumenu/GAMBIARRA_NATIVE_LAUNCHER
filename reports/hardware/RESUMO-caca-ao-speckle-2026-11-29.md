# Resumo: caçada ao speckle 3D (RX 550) — 2026-11-29

| Campo | Valor |
|---|---|
| Data | 2026-11-29 |
| GPU | RX 550, 2 GB |
| Métrica usada | "SpeckleFrac" (fração de pixels de alto-croma/extremos na metade inferior do PNG de present) |
| Documentos relacionados | `ANALISE-ACADEMICA-3D-speckle-RX550.md`, `PLANO-exportar-RKP-para-gambiarra.md` |

## O que foi eliminado nesta sessão

1. **NaN/Inf por ray-tracing sem BVH** — confirmado e corrigido, mas **não é a causa do speckle visível**.
   - Com `GAMBIARRA_BVH_BUILDER=0`, as pipelines `CS_GenerateRayCoords`, `CS_RayBudgeting*`, `CS_RaytraceVBuffer*`, `CS_DownsampleFarDistanceTargetDepth`, `CS_RayPrePass*` e `CS_DeferredFallbacks*` liam uma BVH nunca construída e produziam NaN/Inf medido (100% em alguns targets).
   - Corrigido estendendo `pipeline::make.rs::left_out()` para também deixar essas pipelines de lado quando a BVH está off.
   - Commit `6d2e57f`, já em `main` e `codex/gambiarra-main-synced`.
   - **Verificado com `GAMBIARRA_TARGET_STATS`:** zero NaN/Inf em um frame completo de gameplay após o fix.
   - **Mas o SpeckleFrac não mudou** (24.1% → 24.2%, estatisticamente igual) e a inspeção visual do PNG mostra a mesma densidade de speckle em casas/vegetação/guindaste. Ou seja: era um bug real, mas um bug diferente do que causa o artefato visível.

2. **Reativar a BVH inteira (`GAMBIARRA_BVH_BUILDER=1`) como teste A/B** — inconclusivo e inviável nesta GPU.
   - 5/5 tentativas nem chegaram ao gameplay (travaram em maxdraw 11–53, ~180s cada) — a RX 550 de 2GB não sustenta o custo de VRAM/carga do builder completo.
   - Não serviu como confirmação nem como refutação da hipótese de RT; abandonado como caminho de teste.

## O que foi confirmado como causa provável (ainda não 100% fechado)

**Shader `cb8af919d9e2512c`** (pixel shader) é o **último escritor real** dos render targets que aparecem precocemente garbled no frame — confirmado via correção metodológica em `draw.rs` (ver abaixo), não é artefato de rotulagem errada.

Características do shader, via disassembly do DXIL traduzido (`dxc -dumpbin`):
- **Sem nome embutido** (nem via scanner de `program_name()`, nem via `strings` cru).
- **Zero outputs declarados em OSG1** (sem `SV_TargetN` clássico).
- **Zero bindings estáticas rastreáveis** (nenhum root CBV/SRV/UAV/indexed-view fixo).
- Mas, no corpo do DXIL: **14 chamadas `dx.op.textureStore.f32`**, escrevendo em **7 handles de textura distintos**.
- Cada handle vem de `dx.op.createHandleFromHeap` com **índice calculado em runtime a partir de dados do cbuffer** (`(cbuf_value + offset) >> 5`) — i.e., indexação bindless dinâmica (padrão SM6.6 `ResourceDescriptorHeap`), não um slot fixo do root signature.
- Coordenadas de escrita vêm de `fptoui` da posição de pixel (`SV_Position`), consistente com escrita full-screen-ish por pixel.

**Leitura arquitetural:** é um shader de G-buffer que **escolhe dinamicamente, por material, em qual textura escrever**, via índice calculado a partir do cbuffer daquele material. Tecnica legítima e conhecida no Xbox Series, que o rastreador estático de bindings do gambiarra (`resource::Resources`, classificação em `root_cbvs`/`root_srvs`/`root_uavs`/`root_indexed_views`) não cobre.

## Hipótese líder (não verificada ainda)

Se o índice de heap calculado em runtime (a partir do cbuffer daquele material específico — provavelmente os materiais de vegetação/speckle-heavy) resolve para um slot do heap de descritores do gambiarra que está:
- **vazio/não preenchido**, ou
- **preenchido com um recurso de formato/dimensão diferente** do que o shader assume via `annotateHandle` (type confusion),

então a leitura/escrita sai como **dado real de outro lugar** — exatamente o padrão de "alta entropia, bem distribuído, dado real lido do lugar errado" (não NaN/placeholder) que caracteriza o speckle desde o início desta investigação.

## Correção metodológica que sustenta a confiança no achado

`crates/gambiarra-gpu/src/draw.rs` — **local, ainda não commitado**:
- Antes: os render targets só eram rotulados com o nome da pipeline no momento do bind (`OMSetRenderTargets`/`set_targets()`). Draws repetidos no mesmo conjunto de targets mantinham o rótulo da PRIMEIRA pipeline, mesmo que draws posteriores (de shaders diferentes) escrevessem o lixo real.
- Fix: re-rotular todo target bindado a cada draw real (`self.drew(...)`), via `GAMBIARRA_TARGET_STATS`/`note_target_label`.
- Rebuild + reteste confirmou: o hash `cb8af919d9e2512c` permanece como escritor atribuído mesmo com o fix — ou seja, é genuinamente o último escritor, não um artefato de rotulagem.

## Pendências

1. **Commitar e empurrar** o fix de rotulagem por-draw em `draw.rs` (verificado funcionando, só falta git add/commit/push).
2. **Decidir** sobre o teste diagnóstico temporário `imprime_assinatura_de_um_container_salvo` em `crates/gambiarra-shader/src/emit/mod.rs` (gated `#[ignore]`, zero efeito em produção) — manter como ferramenta reutilizável ou descartar.
3. **Próximo passo de investigação, ainda não iniciado:** auditar `crates/gambiarra-gpu/src/descriptor/host.rs` — como o gambiarra emula `createHandleFromHeap`/`annotateHandle` para indexação de heap computada em runtime, e se um índice calculado pode resolver para um slot vazio, obsoleto ou de tipo incompatível. Essa é a auditoria pesada que ainda não foi feita.
4. Pendência antiga, não respondida pelo usuário: o que fazer com `C:\Users\X\Desktop\VISUALIZE\rkp\rkp2` (cópia de backup obsoleta confirmada).

## Decisão de tecnologia (não executada)

Usuário perguntou C++ vs. Rust para o nativo (RKP) e depois pediu para focar no gambiarra em vez disso ("esqueça isto do c++ por enquanto e mete marcha no outro"). Essa decisão de linguagem ficou em aberto, sem ação.
