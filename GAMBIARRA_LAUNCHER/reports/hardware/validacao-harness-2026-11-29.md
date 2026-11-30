# Validação do harness e dos classificadores — 29/11/2026

## Estado

Nenhuma execução do jogo foi feita nesta rodada. Os termos legais continuam sob responsabilidade pessoal do usuário; o gate do marcador de mundo fica pendente.

## Harness

Arquivo: `scripts/run-loop.py`. Commit de partida: `0d1a0d2869be1f1630f23f1a1b16f92d3162b643`. Hash do runner `target/diag/gambiarra-cli.exe`: `0c33ac31ffd4164fbdac4144785bd37f713f130a17d2ac91b404a9375e15fb8a`.

Mudanças: Job Object com `KILL_ON_JOB_CLOSE`, filho iniciado suspenso e anexado ao job antes de retomar, `TerminateJobObject` em timeout/fatal, espera e verificação de PIDs, fallback `taskkill /T /F` apenas se o job falhar. O sumário passou a ler `GAMBIARRA_CAPTURE` efetivo, registrar config sanitizada e aceitar `--discard-frames`.

| Validação | Comando | Resultado |
|---|---|---|
| Sintaxe | `python -m py_compile scripts\run-loop.py` | ok |
| Timeout com filho vivo | `python scripts\run-loop.py --label job-timeout --self-test --timeout 2` | `SELFTEST_OK`; modo `job`; 2 PIDs; 2,0 s solicitados, 2,0 s reais; `zero_orphans=true` |
| Fatal com filho vivo | `python scripts\run-loop.py --label job-fatal --self-test --self-test-fatal --timeout 5` | `SELFTEST_OK`; modo `job`; 2 PIDs; exit 3 em 0,4 s; `zero_orphans=true` |
| Verificação externa | `Get-Process -Id <pids>` | os quatro PIDs das duas corridas anteriores não existem |
| Captura redirecionada | `--self-test --env GAMBIARRA_CAPTURE=$TEMP\opencode\fake-capture-check` | `frames: 1` no caminho efetivo; antes reportava `0` |
| Limpeza restrita | `--discard-frames` | só remove a pasta de captura se ela estiver dentro da pasta nominal da corrida |

## Classificadores

Teste com linhas sintéticas, carregando o módulo diretamente:

| Linha | Bucket |
|---|---|
| `host Shader Model 6.6 support supported=true` | nenhum (falso positivo removido) |
| `host mesh shader support supported=false` | `mesh_missing` |
| `the host GPU does not support Shader Model 6.6 ...` | `sm66_refused` |
| `the host GPU has no mesh shaders (or no shader model 6.6)` | `mesh_missing` |
| `the first frame of 500 draws or more: frames 10 and 14 are captured` | `world_frame` |

Este último era um defeito adicional: o regex antigo procurava `the world.s first frame`, que não existe na mensagem emitida por `crates/gambiarra-gpu/src/capture.rs:137-142`; o marcador de mundo nunca seria contado. Agora ambos os padrões são aceitos.

## Próximo gate

Com o usuário tendo aceito os termos diretamente no jogo: abrir sem `GAMBIARRA_KEYS_FILE`, perfil isolado, corrida curta `diag` com `GAMBIARRA_CAPTURE_WORLD`, cruzar o marcador com observação externa da janela e só então congelar a matriz B-limpo/B-oficial para as seis corridas de 120 s.
