# Mapeamento DLLs e RKP-Nativo — 2026-11-29

## Escopo e decisões registradas

- Objetivo imediato: destravar o benchmark na RX 550 e avaliar as duas trilhas (HLE atual do launcher vs. portabilidade nativa do RKP).
- Os originais GDKX ficam **somente em sandbox local**, fora do Git e de qualquer documento publicado. Não foram copiados para o repositório nem carregados.
- A fonte de portabilidade é o snapshot local do RKP em `Downloads\LEIA\RKP`, sem histórico Git; todo arquivo portado deve ter seu hash registrado antes da cópia.
- Nenhum termo legal do jogo foi aceito automaticamente; a navegação inicial continua sendo decisão pessoal do usuário.

## Sandbox das DLLs

Pasta: `%TEMP%\opencode\gambiarra-dlls-20261129-210950` (fora do repositório, criada para esta rodada).

| DLL | SHA-256 verificado | Origem | Uso nesta rodada |
|---|---|---|---|
| `xmem.dll` | `958ec1fe…cd48d1` | OpenScarlett MIT, commit `48a98fcd…` | referência de ABI, não carregada |
| `d3d12_xs.dll` | `8084c7a9…9dd557` | OpenScarlett MIT, commit `48a98fcd…` | referência de ABI, não carregada |
| `xg_xs.dll` | `314ace2e…b9436` | OpenScarlett MIT, commit `48a98fcd…` | referência de ABI, não carregada |
| `chad.dll` | `f9da4573…87259f` | OpenScarlett MIT (não existe versão GDKX) | referência de ABI, não carregada |

Os quatro hashes conferem com `SHA256SUMS.txt`. Os originais `GDKX-10.0.26100.9661-originais` permanecem na pasta de origem: são binários Xbox/GameOS de extração de terceiro, proprietários, e não são substitutos plug-and-play para Windows. `chad.lib` existe no GDKX, mas `chad.dll` não.

## Matriz de imports: o launcher já resolve o que as DLLs oferecem

Fonte: `verificacao/game_scarlett_master-imports-ghidra.txt` (68 bibliotecas). As quatro DLLs não bastam para iniciar o título; o launcher já possui HLE Rust para os principais imports console.

| Import do título | HLE no GambiarraLauncher | Equivalente no RKP | Situação |
|---|---|---|---|
| `XMEM.DLL` | `crates/gambiarra-hle/src/modules/xmem.rs` (`XMemAlloc`, `XMemVirtualAlloc`, páginas físicas, hooks) | `crates/sistema/src/modulos/xmem.rs` | sobreposição direta; comparar, não substituir |
| `D3D12_XS.DLL` | `modules/d3d12x.rs` + `crates/gambiarra-gpu/src/device.rs` | `crates/motor/src/d3d12x.rs`, `com.rs` | sobreposição direta |
| `XG_XS.DLL` | `modules/xg.rs` (`XGSuggestSwizzleMode`, `XGCreateTextureComputer`) | `crates/sistema/src/modulos/layout_textura.rs` | sobreposição direta |
| `CHAD.DLL` | `modules/dsp.rs` (`XDsp*`) | `crates/sistema/src/modulos/audio_dsp.rs` | sobreposição direta |
| `XCRDAPI.DLL` | `modules/dstorage.rs` | `crates/sistema/src/modulos/armazenamento_direto.rs` | sobreposição direta |
| `GAMEINPUT.DLL` | `modules/gameinput.rs` | `crates/sistema/src/modulos/entrada.rs` | sobreposição direta |
| `XAPU.DLL`, `ACPHAL.DLL` | `modules/apu.rs`, `modules/audio.rs` | `audio_xma.rs`, `audio_opus.rs`, `ponte_audio_externo.rs` | sobreposição parcial |
| `XBOXBVHBUILDER.DLL`, `BINK2SCARLETT.DLL`, `AMD_FIDELITYFX_LOADER_XBOX.DLL`, `LIBHTTPCLIENT.GDK.DLL` | `modules/scarlett.rs` | `crates/sistema/src/modulos/*` | stubs de aceitação |
| `MFPLAT/MFREADWRITE`, `WINHTTP`, CRT, `api-ms-win-*` | host Windows | host Windows | sem ação |

Consequência: carregar as DLLs OpenScarlett no lugar do HLE atual **desligaria** implementações já testadas. Elas servem como oráculo de ABI/exportações, não como substituição da base.

## Mapa de portabilidade RKP → launcher

O RKP é GPL-3.0-or-later, como o launcher; a portabilidade é compatível com atribuição de autoria. O snapshot não tem histórico Git: registrar hash de cada arquivo de origem antes de copiar.

| Prioridade | Origem RKP | Destino no launcher | Critério de aceite |
|---|---|---|---|
| P0 | `crates/motor/src/{memoria_gpu,enderecos,indice_paginas,descritores}.rs` | `crates/gambiarra-gpu/src/{memory,memclass,inplace,descriptor,residency}.rs` | só trechos já estáveis na fatia3-23; explicar falha medida |
| P0 | `crates/shaders` (RDNA2 → IR → HLSL → DXIL) | `crates/gambiarra-shader` | adaptar a wave64; não importar premissas wave32 |
| P1 | `crates/carregador/src/execucao.rs`, TLS slot 0 | `crates/gambiarra-loader` | teste que falha antes e passa depois |
| P1 | `crates/sistema/src/modulos/{audio_dsp,entrada,layout_textura}.rs` | `crates/gambiarra-hle/src/modules/*` | A/B isolado, sem mexer na janela medida |
| P1 | `testes/jogo-falso`, `dll-falsa`, `scripts/*.ps1` | testes e harness do launcher | nomes `GAMBIARRA_*`, sem nomes de terceiros |
| P2 | `crates/formatos` (tiling, zlib, XMA) | `crates/gambiarra-formats` | `addrlib` apenas como especificação; FFmpeg só como DLL dinâmica |

**Estado do RKP:** fatia3-23 produziu a primeira imagem correta; fatia3-24 regrediu com `0x887a0005`, FPS caindo de ~800 para 10 e `DIAG_PIXEL` lendo zero. Suspeita registrada no handoff: o readback de 3 pontos imediatamente antes do `Present`. Portar o estado da fatia3-23, não o da fatia3-24.

**Excluído:** binários GDKX no repositório/site, DLSS, Mesa/RKP-Unlocked, shaders e assets do jogo, caminho wave32/RTX, BCPack sem especificação pública, fatias 4–8b.

## Próximos gates

1. Harness com Job Object e zero órfãos, validado com processo descartável.
2. Classificador `mesh_missing` corrigido; marcador de mundo cruzado com observação externa.
3. Só depois: seis corridas T-00 B-limpo/B-oficial na mesma cena e configuração efetiva.
