# Investigação e pontos de ataque — 28/11/2026

Resumo do que foi descoberto na sessão de 28/11 e os caminhos de ataque para
a próxima, na máquina de referência **Radeon RX 550 (2 GB, GCN4, sem mesh
shaders, sem Resizable BAR)**. Complementa o estudo principal
[`estudo-via-amd-rx550.html`](estudo-via-amd-rx550.html) (seções 9–16).

Convenção: ✅ medido/verificado · 🔶 forte indício · ❓ em aberto · ⛔ descartado.

---

## 1. Descobertas verificadas

### 1.1 O gargalo é memória, não shaders ✅
Escada de cortes (640×360, mesma cena):

| O que foi tirado | ms/quadro |
|---|---|
| Nada (1080p) | 2.196 |
| Resolução interna 720p | 1.544 |
| Tudo no mínimo (360p) | ~830 |
| + todos os compute shaders | 585–1.124 |
| + **todos os shaders** (jogo não desenha nada) | **266–487** |

Mesmo sem nenhum shader do jogo, a camada sozinha gasta 266–487 ms/quadro
(teto de ~3 fps). Tirar efeitos do jogo rende quase nada.

### 1.2 Onde está a memória ✅
- VRAM: **2.754 MB em uso para 1.564 MB de orçamento (176%)**. O excesso vai
  para a RAM e é lido pela placa pelo barramento (PCIe x8, ~8 GB/s).
- ~6,8 GB de buffers em heaps de upload na RAM (memória compartilhada).
- Alvos de renderização de tamanho fixo ocupam ~1 GB mesmo em 360p.
- Texturas do jogo: só 245 MB (por isso cortar textura rende pouco).
- Biblioteca de pipelines em disco: **0 MB** (recompila tudo a cada execução).

### 1.3 O jogo declara a intenção de cada memória ✅
Via instrumentação nova `memclass` (lê a proteção de `XMemVirtualAlloc`):
- **~1,28 GB marcado como write-combined** (`0x2404`): a CPU escreve, **nunca
  lê de volta**.
- ~1,6 GB `0x22004` (GPU + cacheável), ~218 MB só-CPU.

Mas as **janelas espelhadas** (o que custa barramento) **não vêm de
`XMemVirtualAlloc`** — vêm de memória **mapeada por seção**
(`CreateFileMappingW`), então a proteção de alocação não as classifica.

### 1.4 As janelas espelhadas são quase todas só-leitura da GPU ✅
Classificando as janelas pelo que a GPU faz (`window_cover_by_written`):
- **~1,9 GB são entrada só-leitura** (a GPU lê, nunca escreve).
- **0 MB são escritos pela GPU.**

A cópia de volta cara (43 ms achando pedaços + 19 ms devolvendo) roda sobre
**outro** conjunto, menor (cópias de buffer na placa, ~12 MB/quadro).

### 1.5 A cena preta NÃO é iluminação zerada 🔶
Via `GAMBIARRA_WALLS_TRACE=1`, os read-backs do medidor de exposição/luminância
chegam ao título **não-zero e até altos** (luminância média ~25–85, picos
~8.800–9.000). **A luz existe.** O preto entra depois, na cadeia
tonemap → exposição → composite. Suspeito nº1: a **auto-exposição** lê
luminância alta demais (~8.800 vs ~1–10 normal) e comprime a imagem para
quase-preto. Isso **derruba a hipótese antiga** da seção 5 do estudo.

### 1.6 O jogo trava na tela de Termos da Rockstar 🔶
Capturando a imagem final em quadros específicos (`GAMBIARRA_CAPTURE_FRAMES`),
vê-se que o jogo fica preso na tela **"TERMOS E POLÍTICAS DA ROCKSTAR GAMES"**:
as duas caixas ficam marcadas (✓), mas as teclas **não movem o foco até
"Confirmar"** — só dão Enter na caixa. Por isso, com o save do prólogo, nunca
chegamos ao gameplay. Com o **save avançado** (que já passou dos Termos), o
jogo entrava no gameplay — e era ali que a tela saía preta (ou seja, as telas
pretas de antes eram gameplay de verdade).

### 1.7 Experimentos descartados ⛔
- **wave32→64** (`GAMBIARRA_MERGE_WAVE32`): implementado e validado, mas
  **piora 2–3×** os gathers na RX 550 (a escalarização do compilador do console
  se perde). Fica desligado.
- **Mover janelas para a VRAM** (`GAMBIARRA_WINDOWS_BAR_MB`, heap GPU-upload):
  a RX 550 **não tem Resizable BAR** (`card memory the CPU maps supported=false`),
  e a VRAM já está cheia. Bloqueado duas vezes nesta placa.

---

## 2. Ferramentas de diagnóstico criadas nesta sessão
Todas desligadas por padrão, já commitadas em `origin/main`:

| Switch | O que faz |
|---|---|
| `GAMBIARRA_RENDER_SIZE=LxA` | força a resolução interna do título |
| `GAMBIARRA_CLAMP_EXPOSURE=<max>` | clampa os read-backs de luminância/exposição (testar o preto) |
| `memclass` (`memory by class`) | split da memória pela proteção que o jogo declara |
| `window_cover_by_written` | split das janelas por "a GPU escreve?" |
| `GAMBIARRA_WALLS_TRACE=1` | loga os read-backs pequenos (exposição) |
| `GAMBIARRA_CAPTURE_FRAMES=a,b,c` | salva a imagem final em quadros exatos |
| `GAMBIARRA_NEUTRAL_PASSES` | troca saída de um passe por valor neutro, sem travar |
| `GAMBIARRA_DUMP_TARGETS` + `PRESENT_TARGET` | inspeciona alvos de renderização |

---

## 3. Pontos de ataque (por prioridade)

### A. Destravar a tela de Termos ✅ causa achada / ❓ falta confirmar
Sem passar dos Termos, não dá para ver o gameplay nem testar a exposição.

**Mapeamento teclado→controle confirmado no código** (`gameinput.rs`,
`FALLBACK_BUTTONS` e `key_code`): o jogo lê o teclado como um gamepad virtual.
- `Enter` → botão **A** (Selecionar/Confirmar) · `Esc` → MENU · `Back` → B
- `Up/Down/Left/Right` → D-pad · `Tab` → VIEW · `X`/`Y` → X/Y
- `Q`/`E` → ombros · `F`/`H` → cliques de analógico · sticks: WASD / IJKL · Z/C triggers

**O erro da nossa sequência:** o layout dos Termos é **[caixa1, caixa2,
Confirmar]**. O nosso `GAMBIARRA_KEYS` marcava as duas caixas e parava na
caixa 2 — faltava **mais um Down (até "Confirmar") + Enter**. Os Enters
posteriores só re-alternavam a caixa 2.

**Sequência corrigida a testar** (após as caixas, descer e confirmar, com
repetição por segurança de timing):
```
GAMBIARRA_KEYS=30:Enter,40:Enter,56:Enter,60:Down,64:Enter,68:Down,72:Enter,76:Down,80:Enter,120:Down,124:Enter,170:Down,174:Enter
```
A tentativa anterior (`78:Down,82:Enter`) não confirmou por falha pontual de
início da corrida, não por erro de lógica.

**Atalho possível:** o pacote de saves em `§8` traz um autosave `Player~v13`
(progredido) que carregaria direto no "Continuar" e pode **pular o prólogo e
os Termos** de uma vez — a testar, com backup.

### A-bis. Fluxo de abertura mapeado ✅ (28/11, tarde)
O pacote de saves completo (`§8`, Player v13 + SARC0000/0001 + SARC0015 v60 +
Settings) **funciona**: numa corrida o jogo chegou ao **frame 5663 com o mundo
renderizando** (missões, cascade shadows, peds). A navegação por teclado
confirmada (Enter=A, Down=D-pad) passou dos Termos. O fluxo de abertura é longo
e cada tela precisa de A/navegação: **Termos → "Terminar de configurar?" →
Avisos Legais → Brilho (tela escura por design) → carregamento → gameplay**.
⚠️ **Custo:** o jogo roda a ~1 fps e é instável — numa corrida chega ao mundo,
noutra trava numa tela de carregamento escura (frame ~2048). Iterar ao vivo é
caro e irregular; **preferir diagnóstico por código ao invés de corridas
cegas**.

### B. Confirmar a causa da cena preta 🔶 (hipótese da exposição ENFRAQUECIDA)
Com o save avançado, o **gameplay foi alcançado e está preto** (usuário
confirmou ao vivo: "nenhum veículo aparece, tudo preto"). Mas em gameplay os
read-backs de luminância/exposição estão **normais** (~0,06–1,9), **não** os
~8.800 de antes (que eram de uma fase específica, menus/loading). Isso
**enfraquece** a hipótese da auto-exposição: se a luminância é sã e a cena segue
preta, o preto vem de outro ponto. `GAMBIARRA_CLAMP_EXPOSURE=10` não tornou a
cena visível. Novos suspeitos, em ordem:
1. **Descritores lendo slot nulo** — o log tem 261 avisos do tipo; na máquina
   RTX (relatório consolidado, N5) "vistas além do heap de 1.000.000 leem slot
   nulo" e dá textura preta. Checar o limite do heap de vistas e texturas que
   coincidam.
2. **Composite / FSR** — dumpar entrada e saída de `PS_Composite`; a DLL do
   upscaler de console é recusada (`§3.F`).
3. Exposição — rebaixada a co-suspeito, não principal.

**Caminho sem corridas cegas:** instrumentar por código o passe suspeito
(dump de I/O por nome de passe, ou contagem/efeito dos slots nulos), já que a
cena HDR é escrita por compute/UAV que o `DUMP_TARGETS` (RTV) não pega.

### B-old. Confirmar a causa da cena preta 🔶
Depois de (A), com gameplay real:
- Rodar com `GAMBIARRA_CLAMP_EXPOSURE=10` e ver se a cena aparece. Se aparecer,
  a causa é a auto-exposição lendo luminância alta demais.
- Suspeitos de código do título: `PS_CalculateExposure`, `PS_ResetExposure`,
  `PS_ComputeBilateralGridBaseLogLuminance`, `PS_Composite`.
- Se o clamp não resolver: dumpar entrada/saída do `PS_Composite` (a cena HDR
  é escrita por compute/UAV, que o `DUMP_TARGETS` atual não pega — precisa de
  um dump por nome de passe).

### C. Posicionamento de memória (o maior ganho de desempenho) ❓
- **Fase 2 — não devolver o que a CPU não lê:** pular o `EXACT_BACK`/busca de
  escritas nas regiões write-combined. Guiar pelo que o write-watch observa,
  não pela proteção de alocação (as janelas são memória de seção).
- **Fase 3 — janelas só-leitura na placa:** os ~1,9 GB só-leitura deveriam
  viver na VRAM. **Bloqueado na RX 550** (sem ReBAR + VRAM cheia); rende numa
  placa com ReBAR ou VRAM suficiente (RDNA2/RTX).
- **Fase 1b — ligar janela→região:** medir o acesso observado (lê de volta?)
  por janela, já que a proteção de alocação não alcança a memória de seção.

### D. Cache de pipelines persistente 🔶 causa conhecida, frágil
A biblioteca grava 0 MB → recompila ~2.400 pipelines por execução, e 290–1.635
draws/quadro são descartados "sem pipeline" nos primeiros minutos.
**Investigado em `pipeline/library.rs`:** o cache **existe**, mas o save é
frágil. A biblioteca é um arquivo **mapeado** (não lido para um buffer); ao
salvar, o novo arquivo é renomeado por cima e, com o handle fechado, o Windows
larga as páginas antigas, que **passam a ler zeros** — o driver, recebendo um
pipeline de zeros, **remove o dispositivo** (`DXGI_ERROR_DRIVER_INTERNAL_ERROR`,
runs 72/73/82). Há mitigações: `GAMBIARRA_LIBRARY_HANDLE=0` (fecha o handle,
comportamento antigo) e `GAMBIARRA_LIBRARY_MAP=0` (buffers em vez de mapa).
**Próximo:** verificar se o save está de fato ligado e persistindo nas nossas
corridas (o "0 MB" sugere que não), e se as mitigações evitam o device-removed;
depois, rodar `gambiarra-cli warm` no 1º boot.

### F. DLL AMD FidelityFX / upscaler ❓
O **loader da FidelityFX** do pacote roda (não é stub). Mas o **upscaler de
console** `amd_fidelityfx_upscaler_xbox.dll` é **recusado** pela política de
DLLs do host (`kernel.rs`, `HostPolicy::allows`) — é uma DLL de console, não da
lista permitida. Com o upscaler ausente, o caminho de upscaling do título fica
sem a contagem de fases do jitter e **dividia por zero** quando a resolução
interna fica abaixo da saída; hoje o `GAMBIARRA_RENDER_SIZE` remenda isso com um
anel falso de 8 fases.
**Por que importa:** FSR real = renderizar menos pixels e escalar de volta =
**ganho direto de GPU** numa placa fraca, melhor que só baixar a resolução.
**Opções a investigar:**
1. Stub próprio de `ffxQuery`/upscaler que devolva uma contagem de fases sã e
   faça pass-through (sem upscale) — mais limpo que o patch de bytes.
2. Wirar um FSR do lado do PC (a DLL de console não roda no host D3D12) para
   upscaling de verdade.
3. Ver como os forks (Belobug, VILauncher) tratam a FSR/FidelityFX.
Observação: o upscaler também participa do composite final — vale descartá-lo
como co-suspeito da cena preta junto com a auto-exposição (`§3.B`).

### E. VRAM / RAM do PC ❓
Processo chega a 15,9 GB; PC fica com 456 MB livres. Revisar 241 listas nunca
resetadas e 1,26 milhão de alocações pequenas. As Fases 2–3 já derrubam parte.

---

## 4. O que já está provado que NÃO vale a pena
- Cortar efeitos/shaders do jogo (o custo não está neles) — §1.1.
- Baixar resolução abaixo de 720p (o custo não é por pixel) — §1.1.
- Juntar grupos wave32→64 nesta placa — §1.7.
- Mover janelas para a VRAM **nesta placa** (sem ReBAR) — §1.7.
- Culpar a iluminação pela cena preta — §1.5.

---

## 5. Decisão de hardware
Vários muros da RX 550 são de **capacidade de hardware, não de software**:
sem mesh shaders (35% dos shaders do título), sem Resizable BAR, 2 GB de VRAM
para ~2,75 GB de uso. O experimento que o estudo inteiro aponta como decisivo
continua sendo **rodar numa placa que atende os requisitos** (RDNA2/RTX, mesh
shaders, ReBAR, ≥8 GB): lá a camada ficaria barata e o custo seria o do jogo,
não o nosso.

---

## 6. Referências externas
Projetos irmãos (launchers/forks do VIctory).

- **VILauncher** `dazacode/vilauncher` v1.1.0 — launcher (Tauri/Rust) para
  runners VIctory. **Licença GPL-3.0-or-later** (verificado): podemos estudar e
  adaptar o código, desde que mantenhamos GPL-3.0 e demos crédito. Fork do
  Mandyhub. **Atenção:** é um *launcher* (gerencia runners), não o runtime —
  o nosso GambiarraLauncher é o *runtime*.
- **AmericasLauncher** `isaac-btw/AmericasLauncher` — launcher C# com UI de
  runners, dependências por winget. Sem licença (só design).
- **ScarlettPort** `ZigZagBoi1/ScarlettPort` — outra camada de compatibilidade
  Xbox Series em Rust, com launcher próprio. Sem licença (só design).
- **Belobug / VIctory-Belobug-AMD** — fork do VIctory (AMD); já portamos dele
  `TEXTURE_MAX`, `PRESENT_TARGET`, `AMBIENT_TINT/FILE`, `KEYS_FILE`. GPL-3.0.

---

## 7. VILauncher v1.1.0 — o que mantemos e o que vale comparar
O VILauncher é GPL-3.0, então dá para adaptar. Como ele é um *launcher* e nós
somos o *runtime*, a maior parte dos recursos dele não se aplica direto; o que
interessa são os pontos que tocam o comportamento do runtime VIctory, que é
primo do nosso.

| Recurso do VILauncher v1.1.0 | Status para nós |
|---|---|
| **Add-on "memory stack"** (patches de memória para forks, manifesto JSON) | 🎯 **Prioridade.** É o nosso tema (Fases 1–3). Buscar os patches (ficam numa branch `vilauncher/<id>` do projeto alvo) e comparar com o que medimos. Ainda não localizei o conteúdo exato. |
| **Controller keys** (24 controles do teclado) | ✅ Já temos equivalente: `FALLBACK_BUTTONS` em `gameinput.rs` mapeia teclado→gamepad (ver §3.A). Confirma o mapa para destravar os Termos. |
| Recusa de Shader Model 6.6 = problema do Agility SDK | Temos `agility.rs` (Agility 618). Conferir se a nossa mensagem já aponta isso. |
| Correção de hash do Agility SDK | Comparar com a nossa verificação de hash do Agility. |
| Guarda a resolução de saída padrão | Temos `GAMBIARRA_RENDER_SIZE` + campo de preset. |
| Add-ons por manifesto JSON, rollback por branch | Ideia de design: aplicar "perfis de patch" por branch. Não urgente. |
| Launcher multiplataforma, winget, UI de runners | Fora do escopo do runtime. Referência para um futuro launcher visual (hoje `apps/gambiarra-launcher/` é só placeholder). |

**O que estamos mantendo do ecossistema:** o nosso runtime já carrega os portes
do Belobug (`TEXTURE_MAX`, `PRESENT_TARGET`, `AMBIENT_*`, `KEYS_FILE`), tem o
equivalente dos controller keys, e a nossa agenda de memória (Fases 1–3) é mais
funda que um "memory stack" genérico porque é medida nesta máquina. O que falta
buscar lá é o **conteúdo** do add-on de memória, para não reinventar patches.

---

## 8. Pacote de saves `GTA-save.zip` (storage.to/Hl64bvhzX)
ZIP de **839 KB, 16 arquivos**, só **dados de save** (nenhum executável):
`LEIA-ME.txt` + `saves/.../` com `Player~333dc56ddffd8ea0/**v13**`,
`SARC0000/v1`, `SARC0001/v2`, `SARC0015/**v60**` e `SettingsProfileSettings/v3`.

- **Como ajuda:** o autosave **`Player~v13`** é progredido e carregaria direto
  no "Continuar" — pode **pular o prólogo e os Termos** de uma vez, destravando
  o gameplay para testar a exposição (`§3.A`, `§3.B`). O `SARC0015 v60` é ainda
  mais novo que o v32 que já tínhamos.
- **Cuidado:** é de um locker **não confiável** (`storage.to`). Antes de usar:
  baixar em pasta isolada, conferir que só há dados de save (sem `.exe/.dll`),
  fazer backup da pasta de saves atual, e copiar só os dados. **Pendente do ok
  do dono** (não baixado ainda). Lembrar que o `SARC0015 v32` fez o jogo travar
  carregando — o `Player~v13` pode ter o mesmo risco.
