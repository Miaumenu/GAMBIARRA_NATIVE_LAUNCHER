# Teste prático — GambiarraLauncher — 2026-11-29

**Resultado geral: INCONCLUSIVO para benchmark em jogo.** Usei o repositório GambiarraLauncher do usuário. O executável abriu, criou dispositivo D3D12, apresentou quadros e aceitou entrada virtual. A navegação chegou à tela “Rockstar Games Legal Terms & Policies”, com as caixas de Privacy Policy e Terms of Service desmarcadas. Parei antes de qualquer aceite. Não cheguei a uma cena de jogo com 500 draws; portanto não há medição T-00 válida nem comparação B-limpo/B-oficial.

## Base e ambiente

- Repositório: `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\GAMBIARRA_LAUNCHER`.
- Branch: `feature/title-patch-sha-gate`; HEAD no fechamento: `0d1a0d2869be1f1630f23f1a1b16f92d3162b643` (`docs: registra auditoria baseline e coleta de hardware`). A árvore de fontes estava limpa antes deste relatório.
- Dump: link existente `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\game-dump`; nenhum arquivo do jogo foi copiado para o repositório ou alterado.
- Hardware auditado com as ferramentas C++ do projeto: Ryzen 7 3700X, 24.488 MiB de RAM, Radeon RX550/550 Series com 2.027 MiB dedicados, wave lanes 64, shader model máximo 6.5 e mesh shader tier 0. Isso não corresponde à RTX 3070 Ti mencionada no briefing anterior.
- Windows 10 Pro N 22H2, build 19045.6466. O driver RX550 reportado pelo audit C++ é 31.0.12029.10015, de 2022-11-30.
- O launcher deste repositório executa `gambiarra-cli.exe` (Rust). Usei C++ para a auditoria e a sonda D3D12 já existentes; não reescrevi nem alterei o motor.

Referências da auditoria C++: `reports/hardware/etapa-0-t03-cpp-2026-11-29.txt`, `reports/hardware/etapa-0-t03-cpp-2026-11-29.csv`, `tools/system-audit/system-audit.cpp` e `tools/gpu-probe/d3d12-capabilities.cpp`.

## O que funcionou

1. `cargo build --release --locked -p gambiarra-cli` compilou o runner de release.
2. Sem o Agility SDK, o título avisou que faltava `D3D12Core.dll` e caiu com `0xC0000005`, lendo o endereço `0x68` não mapeado.
3. Baixei o Microsoft D3D12 Agility SDK 1.614.1 para `%TEMP%\gambiarra-official-20261129-183439\D3D12`. O hash do pacote e a assinatura Authenticode foram verificados pelo script de download. O launcher registrou o SDK 614 como ativo; nenhuma configuração global do Windows foi alterada.
4. Com o SDK, o runner criou o dispositivo D3D12 e chegou ao primeiro `present` em aproximadamente 2–3 segundos. O título pediu 1920×1080; o host ajustou a janela para 1848×1040.
5. O perfil de diagnóstico compilou com `CARGO_PROFILE_DIAG_DEBUG=0`: `cargo build --profile diag -p gambiarra-cli --features diagnostics` terminou com sucesso em 1m35s, sem edição de fontes.
6. A entrada virtual do projeto funcionou. A captura confirmou o seletor local “Player A”, páginas de configuração (“Navigation Experience”, “UI Text Size”, “Subtitles”, brilho padrão 15 e “Finish Setup?”), avisos legais e, por fim, a tela de termos.
7. No teste final, o título continuou apresentando cerca de 30 FPS nos menus, aceitou as teclas `Enter`/`Down` e chegou à tela de Privacy Policy e Terms of Service. Ambas as caixas ficaram vazias; o botão Confirm permaneceu desabilitado.

## Execuções e resultados

| Execução | Configuração | Resultado observado |
|---|---|---|
| Release, sem SDK | `GambiarraLauncher.cmd`, console `series-s`, dados/cache isolados | **Falhou:** aviso de SDK ausente e exceção `0xC0000005` (`read 0x68`). |
| Release, SDK ativo, sem entrada | `GAMBIARRA_LOG=info`, diretórios temporários | **Parcial:** presents contínuos a 30 FPS e 19 draws/frame por cerca de 2 minutos; sem janela observável pelo CUA e sem marcador de mundo. |
| Release, SDK e `GAMBIARRA_KEYS=30:Enter,40:Enter` | Launcher oficial, console `series-s` | **Parcial:** título de janela “Americas | GambiarraLauncher”, 20 draws/frame; uma recusa de pipeline compute com `0x80070057`; sem mundo. |
| Harness, caminho do dump omitido | `scripts/run-loop.py` | **Erro de configuração, corrigido:** encerrou em 1s porque `GAMBIARRA_GAME_DIR` estava vazio (`reading game_scarlett_master.exe`, erro 2). Não é falha do runner. |
| Harness corrigido, 2 teclas | Build `diag`, SDK ativo, timeout nominal 75s | **Parcial:** wave lanes e dispositivo em ~2s, primeiro present em 2,4s, pipelines em 3,2s; menus em 30 FPS e 4–20 draws/frame; sem primeiro frame de mundo. O log contou 2 recusas de pipeline, uma `0x80070057`. |
| Harness, 3 teclas | `30:Enter,40:Enter,56:Enter` | **Parcial:** captura mostrou “UI Text Size”; sem mundo. |
| Harness, 4 teclas | `30:Enter,40:Enter,56:Enter,64:Enter` | **Falhou:** exceção do título `0x80000003` após 6,4s. O relatório de crash tentou enviar um minidump de 15.650.253 bytes a `submit.backtrace.io`; o HLE registrou `HTTP connection blocked`, então a transmissão foi bloqueada. |
| Sessão diagnóstica interativa final | `GAMBIARRA_KEYS_FILE`, uma tecla por vez; capturas em `%TEMP%` | **Inicialização e navegação confirmadas:** chegou à tela de termos com as duas caixas desmarcadas. Encerrada ali, sem aceite. |

## Problemas e limites encontrados

- **Ainda não houve mundo/renderização 3D.** O marcador definido pelo projeto é o primeiro frame com pelo menos 500 draws. Nos logs/capturas válidos desta sessão, o título ficou em menus e avisos, com até 50 draws/frame; o marcador não apareceu. Os 30 FPS medidos pertencem aos menus e não servem como benchmark de gameplay.
- **Pipeline compute recusado:** `0x80070057` (`The parameter is incorrect`), shader `068c90badc86f1fd`. O título continuou renderizando menus, mas o efeito desta recusa sobre a cena de jogo não foi medido.
- **Incompatibilidade de classificação:** o harness contou `mesh_missing` ao encontrar a linha `host Shader Model 6.6 support supported=true`. Isso é falso positivo do regex genérico do harness; o audit C++ da RX550 reporta shader model 6.5 e mesh shader tier 0. Não trato essa linha isolada como prova de suporte físico a mesh shaders.
- **Limpeza do harness:** `scripts/run-loop.py` deixou processos `gambiarra-cli` ativos após timeout/fatal neste ambiente. Encerrei os processos de teste manualmente e confirmei que não restaram instâncias. As próximas execuções precisam verificar o PID ao final.
- O resumo do harness mostrou `frames: 0` porque `GAMBIARRA_CAPTURE` foi redirecionado para `%TEMP%`; os logs registraram capturas e as imagens existiram nesse diretório. Removi apenas as pastas `frames` temporárias depois da inspeção; logs, dados de teste e SDK ficaram fora do dump e do repositório.
- A tela final contém caixas de consentimento de Privacy Policy e Terms of Service. Não marquei nem confirmei nada. O processo foi fechado nessa tela.

## O que não foi medido

- T-00 de 3 × 120 s dentro do mundo, FPS/frametime no gameplay, 1% low, P50/P95/P99.
- Comparação B-limpo contra B-oficial, T-01 PerfMon durante gameplay e T-02 PCIe sob carga.
- Integridade visual/estabilidade de uma cena 3D, VRAM durante gameplay ou TDR no mundo.

## Logs e estado para retomada

- Build de diagnóstico: `%TEMP%\gambiarra-diag-build-20261129.log`.
- Logs do harness corrigido: `target/run-loop/20261129-184903-pratica-confirmacao-caminho-corrigido/` e `target/run-loop/20261129-185156-pratica-tutorial-continua/`.
- Crash `0x80000003`: `target/run-loop/20261129-185432-pratica-tutorial-proxima-pagina/`.
- Sessão final: `%TEMP%\gambiarra-interactive-20261129-190500\stderr.log`, `stdout.log` e `keys.txt`. O perfil de dados/cache foi isolado em `%TEMP%\gambiarra-interactive-20261129-190500\data` e `cache`; as capturas foram apagadas após verificação.
- Para retomar os testes de mundo, o usuário precisa ler e aceitar os termos no próprio jogo. Depois disso, rodar novamente sem replay automático do `keys.txt`, confirmar o primeiro frame de 500+ draws e só então fazer os três intervalos de 120s com a configuração e telemetria registradas. O C++ de auditoria pode ser repetido para coletar um novo snapshot antes das medições.
