# O 3D sai branco/preto (o mundo não aparece) — documento de trabalho

**Status:** EM ABERTO. Documento vivo com tudo que foi medido, descartado e falta testar.
**Última atualização:** 28/11/2026. **Placa:** Radeon RX 550 (2 GB, GCN4, sem ReBAR). **Título:** GTA VI Xbox Series, via GambiarraLauncher.

> **O sintoma, pelas palavras do usuário (observação ao vivo da janela):** "a gente não vê as coisas, não aparece nada, exatamente nada, fica **branco às vezes preto**". E, confirmado por pergunta direta: **os menus/telas 2D aparecem normais; só o 3D (gameplay) fica branco/preto.** É uma cor **sólida** (nada), não uma cena com brilho errado.

---

## 1. O que é certo (medido)

- **2D renderiza (menus, arte de carregamento):** tanto nas minhas capturas quanto na janela do usuário. Prova: capturei o menu "TERMINAR DE CONFIGURAR", a arte dos flamingos, a tela de Termos — todas corretas.
- **3D sai branco/preto sólido** (só o usuário vê, ao vivo — chega ao gameplay; eu não, ver §4).
- **A captura (`GAMBIARRA_CAPTURE`) é "o que chega à tela"** (capture.rs linha 1) — então, onde eu consigo capturar, bate com a janela.

## 2. Hipóteses e status (grupo B do estudo — a imagem final do 3D)

| # | Hipótese | Status |
|---|---|---|
| B-lux | **Exposição/lux**: `ComputeLuxCompressionInfo` devolve fator 0 → ×0 = preto. | **MEDIDO: fator nativo = 0,00000 em todo quadro** com luminância de entrada alta (in2 ~4,5–5,2). Mas: **DESCARTADO como causa única** — troquei o fator constante por **auto-exposição adaptativa** (`fator = clamp(alvo/luminância da cena)`, commit da lux) e o usuário testou: **ainda branco/preto.** Logo o problema é DEPOIS da iluminação. |
| B-mesh | **Emulação de mesh** gera geometria errada que estraga a imagem (apontado por terceiro). | **EM TESTE no gameplay do usuário** (`GAMBIARRA_MESH_EMULATION=0`). No meu lado: sem mesh o jogo roda a 30 fps mas fica preso na tela de LOADING (3 draws) — o mundo do GTA VI é **quase todo geometria de mesh** (17k draws eram mesh), então sem ele sobra cena vazia. Inconclusivo no meu lado; o usuário precisa comparar on/off no gameplay. |
| B-tonemap | **Composite/tonemap HDR→SDR** quebrado: a cena 3D é HDR; sem conversão correta, estoura p/ branco ou zera p/ preto. | **SUSPEITO FORTE.** O exe TEM o passe: strings `Tonemapping_Dyn`, `postfx_tonemap_curve` (scan estático). A lux (que consertei) é ANTES do tonemap. |
| B-desc | **Descritor nulo** no passe final: 261 avisos de slot nulo (vistas > heap de 1M leem slot nulo = textura preta/branca). | **SUSPEITO.** Sonda `GAMBIARRA_DESC_WHY=1`. |
| B-present | **O present lê o buffer errado/vazio** (cor sólida = buffer não tem a cena). | **SUSPEITO** (bate com "cor sólida, nada"). String `userPresent` no exe. |
| B-fsr | **Upscaler FSR4** quebrado no caminho do 3D. | **MENOS PROVÁVEL.** Scan estático: FSR4 **não está no exe** (está na DLL `amd_fidelityfx_upscaler_xbox.dll`); o "NewBE" é um **fallback que funciona** (recria do desc). O `windows.rs:218` confirma que o upscaler roda quando render < saída, com o jitter remendado (`frame & 7`). |

## 3. O que está DESCARTADO

- **VRAM / capacidade da placa** — é um problema REAL e separado (faz o loading dos *meus* runs nunca terminar; VRAM local ~1925 MB vs budget ~1682, piso após cortar render 4K→720p + CARD_BUFFERS=0 + texturas), mas **não é o branco/preto** (o usuário chega ao 3D e vê branco/preto; a VRAM só me impede de chegar lá). Ver `ANALISE-20-hipoteses-gameplay-RX550.md`.
- **Exposição/lux como causa única** — a auto-exposição adaptativa não resolveu.
- **Frame generation** — pesquisado: a RX 550 não suporta (RDNA1/4 ou ReBAR) e a base de 0,3 fps é baixa demais.
- **Personagens invisíveis (Problema A/geometria)** — RESOLVIDO (emulação de barycentrics: 0 recusas de PSO). É problema DIFERENTE do branco/preto.

## 4. O muro de método: eu não alcanço a view 3D

- **Mesh ON:** o mundo (17k draws) estoura a VRAM → Windows pagina → 0,1 fps → loading nunca termina → eu fico na tela de loading (preta + dica), nunca no gameplay renderizado.
- **Mesh OFF:** 30 fps, mas sem a geometria de mesh o jogo fica preso na tela de loading (spinner).
- **O usuário chega ao gameplay** (save avançado, frame ~5663). Logo **os testes decisivos do 3D só rodam no gameplay dele.** Pista a investigar: instalar/usar o save avançado nos meus runs para carregar DIRETO no gameplay (o pack GTA-save.zip já fez isso antes; alguns saves deram problema e foram revertidos — ver [[gambiarra-memclass-fase1]]).

## 5. O que FALTA testar (ranqueado)

1. **Mesh on/off no gameplay do usuário** (`GAMBIARRA_MESH_EMULATION=0`): o branco/preto muda? → isola mesh vs composite. **(em curso)**
2. **Dump dos render targets no gameplay** (`GAMBIARRA_DUMP_TARGETS=1` + `GAMBIARRA_CAPTURE`): qual buffer tem a cena e qual sai branco/preto → aponta o passe exato (tonemap, composite, present). O jeito mais direto.
3. **`GAMBIARRA_PRESENT_TARGET=WxH:fmt:n`**: apresentar um alvo intermediário (pré-composite) no lugar da imagem final — se a cena aparece ali, o composite/present é o culpado.
4. **`GAMBIARRA_DESC_WHY=1`** + os 261 slots nulos: ver se o passe final lê um descritor nulo.
5. **Carregar o save avançado nos meus runs** para eu alcançar o gameplay e rodar 1–4 sem depender do usuário.
6. **Comparar com o fork Belobug** (`fidelityfx.rs`/`external.rs`/`resolution.rs`): o fork "via AMD" faz o passe final (upscale/composite) do host no lugar do console — se o composite é o culpado, portar isso é a correção.

## 6. Correções prováveis (depende de qual teste confirmar)

- **Se mesh:** consertar a geometria do VS leitor (posições/dados errados) — ligado ao trabalho de barycentrics.
- **Se tonemap/composite:** instrumentar/consertar o passe HDR→SDR, ou portar o composite do fork.
- **Se descritor nulo:** corrigir o binding que deixa o slot nulo no passe final (261 avisos).
- **Se present:** apontar o present para o buffer certo.

---

*Ferramentas prontas reusáveis:* `GAMBIARRA_FORCE_LUX` (agora auto-exposição adaptativa), `GAMBIARRA_LIGHT_PROBE`/`_LUX` (mede o fator de lux), `GAMBIARRA_WALLS_TRACE` (luminância), `GAMBIARRA_DUMP_TARGETS`, `GAMBIARRA_PRESENT_TARGET`, `GAMBIARRA_DESC_WHY`, `GAMBIARRA_MESH_EMULATION`. Doc da emulação de mesh/barycentrics: `estudo-via-amd-rx550.html` §3/§3b.
