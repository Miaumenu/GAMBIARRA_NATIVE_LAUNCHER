# O que o fork Belobug-AMD-a-publier tem para nós — 28/11/2026

Comparação do fork **`VIctory-Belobug-AMD-a-publier`** (em `Downloads/`, lido
como referência, **não executado**) com o nosso `GambiarraLauncher`. Esse fork é
da **via AMD** (mesmo alvo que o nosso) e foi apontado como possível ajuda para a
**cutscene preta**. Licença **GPL-3.0** → podemos adaptar mantendo crédito e GPL.

Convenção de prioridade: 🎯 ataca um problema nosso em aberto · 🔧 melhoria ·
✅ já temos equivalente.

---

## 1. Cutscene preta — a causa provável e a ferramenta 🎯 TOP

O fork documenta a lógica de luz do título, que nós **não tratamos**:

- **`ComputeLuxCompressionInfo`** (programa do título, no fim do quadro):
  transforma a faixa de luminância da cena (entrada 5×1) num **fator que
  multiplica TODA a luz do quadro seguinte** (saída: 16 bytes — fator, 1/fator).
  **Se esse fator sai zero/errado, a cena inteira fica preta.** É mais específico
  que "auto-exposição" (que já enfraquecemos: a luminância medida estava sã ~1,9).
- **`PS_CalculateExposure`**: move a exposição para um alvo, dentro de um mínimo e
  máximo que o título define (ambos −5,5 nos quadros gravados = exposição fixa).

**Módulo a portar:** `crates/victory-gpu/src/lightprobe.rs`
(`VICTORY_LIGHT_PROBE=<csv>`). É um **diagnóstico** que grava por quadro:
luminância média, exposição anterior, **fator de lux (entrada e saída)**, e as
médias do resolve/stand-in. Porta direta para VER por que a cena está preta.

**Nota crítica do fork (liga ao nosso suspeito dos 261 slots nulos):** com
`VICTORY_LIGHT_PROBE_LUX=1` desligado, uma corrida "perdeu o dispositivo no passe
seguinte, com uma view do quadro anterior ligada como **raw buffer** onde a forma
normal é **textura**". Ou seja, o programa de lux tem uma **view com formato
errado (buffer cru × textura)** — o mesmo tipo de descritor/slot nulo que
aparece 261× no nosso log.

**Plano:** (1) portar `lightprobe.rs` e rodar na cutscene preta; (2) se o fator de
lux for ~0, está achado; (3) tratar a view do programa de lux como textura.

Nós temos `ambient.rs` (fallback de iluminação) e `PS_ComputeBilateralGridBaseLogLuminance`
no radar, mas **não** o `ComputeLuxCompressionInfo` nem o lightprobe.

---

## 2. Sistema "Renderer port" — a nossa Fase 1–3 feita como conjunto 🎯

O fork tem um sistema coeso de **colocar a memória do título direto na placa**,
numerado (ports #1,#2,#5,#7), todos `off` por padrão. É exatamente o que as nossas
Fases 1–3 atacam, mas já implementado e modular:

| Módulo | Switch | O que faz |
|---|---|---|
| `port.rs` (#1) | `VICTORY_PORT_CONSTANTS` | O heap gráfico de 32 bits do título vira a memória da própria placa (uma das 5 `XMemVirtualAlloc`, achada no `+0x1e86440`). |
| `port_descriptors.rs` (#2) | `VICTORY_PORT_DESCRIPTORS` | As escritas de descritores do título dizem quais slots mudaram; olhar por página de heap mudada. 🎯 liga ao slot nulo. |
| `port_cbv.rs` (#5) | `VICTORY_PORT_CBV` | Constant buffers lidos pela placa onde o título os tem (alinhamento de 16 bytes do console). |
| `port_journal.rs` (#7) | `VICTORY_PORT_JOURNAL` | Diário das últimas esperas da thread de envio. |
| `descriptor_sites.rs` | — | Rastreia os sítios de descritores. |

Comparado a nós: nós temos `memclass.rs` (medição) e `GAMBIARRA_CARD_WINDOWS_MB`/
`WINDOWS_BAR_MB` (mover janelas), mas **bloqueados na RX 550** (sem ReBAR). O
sistema de ports pode ter um caminho que funcione sem ReBAR (heap default com o
título lendo direto), que vale estudar.

---

## 3. Upscaler / FSR 🔧 (liga ao jitter e ao composite)

| Módulo | O que faz |
|---|---|
| `fidelityfx.rs` | Camada na frente do FidelityFX do título (desvia o upscale). Nós recusamos a DLL `amd_fidelityfx_upscaler_xbox.dll`; isto mostra como tratá-la. |
| `external.rs` | Trabalho do host gravado na lista de comandos do título no lugar de um do console (ex.: o upscaler FidelityFX do host). |
| `resolution.rs` | `VICTORY_RENDER_SCALE` / `VICTORY_RESOLUTION` / `VICTORY_OUTPUT` — escala de render. Nós temos `GAMBIARRA_RENDER_SIZE` (remenda o jitter com 8 fases); isto pode ser mais completo. |

Relevante porque o upscaler participa do composite final — co-suspeito da cena
preta junto com o lux (seção 1).

---

## 4. Texturas 🔧

| Módulo | Switch | O que faz |
|---|---|---|
| `texlate.rs` | — | Mede quanto cada textura demora a aparecer como o título pede (latência de streaming). |
| `texstore.rs` | `VICTORY_TEXTURE_STORE=<pasta>` | Guarda os níveis maiores das texturas transmitidas (para não re-baixar). |

Nós temos `TEXTURE_MAX`, `TEXTURE_BUDGET_MB`, `HELD_LEVELS`. O `texstore` é uma
ideia nova (cache de níveis em disco).

---

## 5. Entrada, FPS e diagnósticos 🔧

Interruptores novos úteis: `VICTORY_KBM_GTA`, `VICTORY_MOUSE_SENS`,
`VICTORY_MOUSE_INVERT_Y` (teclado+mouse como no GTA — útil para dirigir o jogo
sem roteirizar teclas), `VICTORY_TITLE_FPS`/`FRAME_INTERVAL_MS` (limite de fps),
`VICTORY_METER_THREAD`, `VICTORY_WAVE_DUMP`, `VICTORY_MEMORY_CATEGORIES`.

O `KBM_GTA` resolveria direto a dificuldade que tivemos de **passar as telas de
abertura** (poderíamos dirigir com mouse+teclado natural).

---

## 6. Resumo: ordem de adoção

1. **`lightprobe.rs`** (seção 1) — ver o fator de lux na cutscene preta. **Top.**
2. Tratar a **view do programa de lux como textura** (corrige o preto + device-loss).
3. **`port_descriptors.rs`** (seção 2) — ataca o slot nulo (outro suspeito do preto).
4. **`fidelityfx.rs`/`resolution.rs`** (seção 3) — upscaler e composite.
5. **Sistema de ports** (seção 2) — a Fase 3 como conjunto, se houver caminho sem ReBAR.
6. `KBM_GTA` (seção 5) — dirigir o jogo pelas telas de abertura sem roteirizar.

Regra de porte: cabeçalho de cada módulo cita arquivo e autor de origem,
`VICTORY_`→`GAMBIARRA_`, mantém GPL-3.0, e passa pela política do `xtask`.
Ver [[gambiarra-cutscene-preta-lux]] e o estudo
[`investigacao-e-ataque-2026-11-28.md`](investigacao-e-ataque-2026-11-28.md).
