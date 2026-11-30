# Relatório geral — Etapa 0: auditoria, baseline e diagnóstico (2026-11-29)

**Decisão: INCONCLUSIVO.** Nenhuma medição de FPS do mundo foi feita. O caminho padrão do lançador (`C:\Users\X\Desktop\MEU PROPIO LAUNCHER\game-dump`) é um link simbólico existente para o pacote completo, e o EXE está presente nele. `GAMBIARRA_GAME_DIR` está vazio nesta sessão, mas o lançador resolve o caminho relativo correto. Correção: a checagem inicial usou um `..` extra e marcou incorretamente o pacote como ausente. Nenhum arquivo do jogo foi copiado ou modificado.

## Escopo e proveniência

- Repositório encontrado em `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\GAMBIARRA_LAUNCHER`.
- Branch ativa: `feature/title-patch-sha-gate`; a branch solicitada no briefing (`estudo-nativo-desempenho`) não está ativa. Não houve troca de branch.
- O arquivo `ESTUDO-NATIVO-DESEMPENHO.md` não foi encontrado pelo nome no repositório. A missão colada foi usada como fonte para os baselines.
- `GambiarraLauncher.cmd`, `apps/gambiarra-cli/src/main.rs`, `apps/gambiarra-cli/src/run.rs`, `apps/gambiarra-cli/src/preset.rs`, presets e `scripts/run-loop.py` foram inspecionados.
- Não houve edição do motor, mudança persistente no Windows, alteração de overclock, HAGS, energia, pagefile ou driver.

## Auditoria das 21 variáveis do lançador

O CMD usa `if not defined`; portanto, cada valor listado é o padrão do lançador, não garantia do valor efetivo. Variáveis já herdadas pelo `cmd.exe` prevalecem. O ambiente do processo filho é herdado; `gambiarra-cli` aplica presets antes de executar o título, mas só preenche chaves vazias, conforme `apps/gambiarra-cli/src/preset.rs`. O lançador não imprime um dump das 21 variáveis efetivas.

| Variável | Padrão no CMD | Uso identificado no código |
|---|---:|---| 
| `GAMBIARRA_AMBIENT_AIR` | `1.5` | Escala do componente ambiente/atmosférico (`gambiarra-gpu/src/ambient.rs`). | 
| `GAMBIARRA_CACHE_DIR` | `%LOCALAPPDATA%\GambiarraLauncher\cache-pareto` | Diretório de cache/configuração (`gambiarra-core/src/config.rs`). | 
| `GAMBIARRA_TEXTURE_NO_WAIT` | `1` | Caminho de carregamento de texturas sem espera síncrona (`host.rs`, `texture.rs`). | 
| `GAMBIARRA_RELAY` | `2` | Caminho de relay/submissão entre host e fila GPU (`host.rs` e módulos host). | 
| `GAMBIARRA_WIDE_BACK` | `1` | Caminho de buffers/backing em `shadow.rs`. | 
| `GAMBIARRA_CARD_REHASH_RUNS` | `1` | Reuso/rehash de trabalho em `host.rs`. | 
| `GAMBIARRA_JOIN_COPIES` | `1` | Agrupamento de cópias (`host.rs`). | 
| `GAMBIARRA_INDIRECT_WINDOW` | `1` | Caminho de janela de comandos indiretos (`draw.rs`). | 
| `GAMBIARRA_RELAY_COPY` | `1` | Cópias no caminho de relay (`host.rs`, `upcheck.rs`, `torn.rs`). | 
| `GAMBIARRA_CARD_STEPS` | `2` | Número de etapas no caminho de trabalho da placa (`host/card_steps.rs`). | 
| `GAMBIARRA_INDIRECT_BATCH` | `2` | Agrupamento de comandos indiretos (`draw.rs`, `indirect.rs`). | 
| `GAMBIARRA_MAP_THREADS` | `1` | Threads no mapeamento de memória do título (`gambiarra-hle/src/modules/xmem.rs`). | 
| `GAMBIARRA_CARD_AWAKE` | `1` | Caminho de manutenção/atividade da placa (`host/awake.rs`). | 
| `GAMBIARRA_SHOW_AFTER` | `1` | Comportamento de exibição/retensão de views (`descriptor/host.rs`, `draw.rs`). | 
| `GAMBIARRA_AMBIENT` | `0.8` | Intensidade ambiente (`ambient.rs`). | 
| `GAMBIARRA_THIN` | `1` | Caminho de listas/comandos finos (`draw.rs`, `host.rs`, `list.rs`). | 
| `GAMBIARRA_JOIN_PARTS` | `8` | Quantidade de partes agrupadas no caminho de fila (`host.rs`, `queue/behind.rs`). | 
| `GAMBIARRA_UPLOAD_AHEAD` | `1` | Antecipação de upload de texturas (`draw.rs`, `popwatch.rs`, `texture/ahead.rs`). | 
| `GAMBIARRA_LEVELS_ON_DEMAND` | `1` | Carregamento sob demanda dos níveis/mips (`preset.rs`, `tiles.rs`). | 
| `GAMBIARRA_CARD_BUFFERS_MIN_KB` | `64` | Limiar de buffers no caminho de `shadow.rs`. | 
| `GAMBIARRA_LOG` | `warn` se `RUST_LOG` não definido | Filtro de log; se `RUST_LOG` já existe, o CMD deixa `GAMBIARRA_LOG` sem padrão (`logging.rs`). | 

O executável recebe `run <exe> --console series-s --execute`. Pela implementação Clap, `--console series-s` seleciona o modelo de console exposto ao título (tipo/disponibilidade de memória); não seleciona a GPU host. `--no-preset` é conflito explícito com `--preset` e evita `preset::apply`; o código ainda resolve console explicitamente como Series S. A execução pelo CMD original não usa `--no-preset`, então o CLI tenta escolher e aplicar o preset do host. O preset baseline não injeta ajustes; o preset GCN conhecido altera mais chaves e é específico de capacidades.

### B-limpo versus B-oficial

| Item | B-limpo | B-oficial |
|---|---|---|
| Inicialização | Invocar CLI diretamente | `GambiarraLauncher.cmd` original em terminal novo | 
| Variáveis GAMBIARRA | Nenhuma herdada; salvar caminho do dump fora do namespace antes de limpar | Defaults do CMD somente para variáveis previamente não definidas; valores herdados prevalecem | 
| Preset | `--no-preset` | CLI aplica preset selecionado, se o diretório de presets estiver acessível | 
| Console | `--console series-s` para equivalência de cenário | `--console series-s` | 
| Estado observado aqui | Não executado: as seis corridas T-00 continuam pendentes | Não executado: as seis corridas T-00 continuam pendentes | 

**Correção metodológica para B-limpo:** preservar o caminho antes de remover variáveis e passar o EXE por caminho absoluto. A remoção de `GAMBIARRA_GAME_DIR` não pode levar à perda do caminho do pacote. O pacote completo deve manter o EXE e seus DLLs lado a lado, pois `run.rs` usa o diretório do EXE como `title_dir` quando `Config.game_dir` não existe. Uma vez validado o pacote, em PowerShell novo:

```powershell
$GameDir = $env:GAMBIARRA_GAME_DIR
if (-not $GameDir) { $GameDir = Join-Path $env:USERPROFILE 'Desktop\MEU PROPIO LAUNCHER\game-dump' }
$GameExe = Join-Path $GameDir 'game_scarlett_master.exe'
if (-not (Test-Path -LiteralPath $GameExe)) { throw "EXE ausente: $GameExe" }
$Runner = 'C:\caminho\para\gambiarra-cli.exe'
$Repo = 'C:\caminho\para\GAMBIARRA_LAUNCHER'
Get-ChildItem Env: | Where-Object Name -Like 'GAMBIARRA_*' | ForEach-Object { Remove-Item "Env:$($_.Name)" }
if (Get-ChildItem Env: | Where-Object Name -Like 'GAMBIARRA_*') { throw 'Ainda existem variáveis GAMBIARRA_*.' }
# Preserve PATH, SYSTEMROOT, LOCALAPPDATA e todo o restante do ambiente não relacionado.
# Inicie $Runner run "$GameExe" --no-preset --console series-s --execute
# em $Repo, registre o ambiente efetivo vazio e aplique limite externo de 120 s.
```

O caminho de exemplo do runner precisa ser substituído por um binário existente. `scripts/run-loop.py` não é baseline limpo: injeta `GAMBIARRA_CAPTURE`, `GAMBIARRA_CAPTURE_WORLD`, `GAMBIARRA_KEYS` e, por padrão, `GAMBIARRA_D3D12_DEBUG`; além disso, encerra 12 segundos após detectar o primeiro frame do mundo. O timeout dele limita startup, não garante 120 segundos de mundo.

## T-00 — Baseline

**Não executado.** Requisito é 3×120 s por baseline no degrau `world` (seis corridas). Não há evidência de chegada a `world`, nem amostras de frametime/FPS, RAM/VRAM, orçamento, uso/frequência GPU, CPU, PCIe, erros ou artefatos. Não é possível aprovar variação ≤5%. A missão do repositório não oferece harness de benchmark físico; `scripts/README.md` afirma que ele ainda é planejado.

## T-01 — Paginação

**Observação pontual, sem jogo:** `\Memory\Pages Input/sec = 0`; `\Paging File(_Total)\% Usage = 7.67064`. É uma amostra pontual de PerfMon, não uma série temporal. Sem processo do jogo ou frametime correlacionado, não informa se houve paginação causada pelo jogo. Contadores suportados foram confirmados (`Memory\Pages Input/sec`, `Paging File(*)\% Usage`). Valor e horário registrados em `etapa-0-observacao.csv`.

## T-02 — PCIe

**Não executado.** GPU-Z não foi localizado no repositório nem no PATH; o probe D3D12 em C++ identifica adaptador e capacidades, mas não consulta PCIe. Geração/largura em repouso e sob carga seguem indisponíveis. `nvidia-smi` também não foi localizado, embora a GPU observada seja AMD.

## T-03 — Windows/hardware

**Parcial.** Um coletor C++ somente leitura foi compilado com MSVC x64 e executado em desktop ocioso às `2026-11-29T21:14:26Z`. Resultados da captura:

| Campo | Valor observado |
|---|---|
| Windows | Windows 10 Pro N, 22H2, build 19045.6466 |
| CPU | AMD Ryzen 7 3700X 8-Core Processor |
| RAM | 24.488 MiB total; 9.563 MiB disponíveis na captura |
| Pagefile | `C:\pagefile.sys`, 24.576 MiB alocados, 1.876 MiB em uso, pico 5.331 MiB |
| Plano de energia | High performance; GUID `8C5E7FDA-E8BF-4A96-9A85-A6E23A8C635C` |
| HAGS | `HwSchMode` não configurado no registro; estado efetivo ligado/desligado não comprovado |
| GPU e driver | Radeon RX550/550 Series, `0x1002:0x699F`, VRAM dedicada 2.027 MiB; driver AMD `31.0.12029.10015`, data `2022-11-30` |
| Capacidades | D3D12 disponível, mesh shader tier 0, wave lanes 64–64, Shader Model 6.5 |
| Orçamento de VRAM | DXGI local 1.723 MiB; uso local deste processo 0 MiB. Snapshot ocioso, não é telemetria do jogo. |

DXGI listou duas entradas Radeon com mesmos nome/vendor/device e LUIDs diferentes, além do Microsoft Basic Render Driver. O coletor preservou as entradas sem inferir que correspondam a placas físicas distintas. A GPU observada é a RX 550, não a RTX 5070 de referência. O dado anterior do relatório, obtido via PowerShell/WMI, estava incompleto devido a `Access denied`; a leitura nativa atualiza esses campos. `MMAgent` segue sem consulta bem-sucedida.

### Coletor C++ do T-03

Código: `tools/system-audit/system-audit.cpp`. O programa consulta Win32, SetupAPI, DXGI e D3D12, não inicia o jogo e não altera configurações. Compilação executada sem avisos com Visual Studio 2022 x64:

```bat
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
cl /nologo /std:c++17 /EHsc /W4 /DUNICODE /D_UNICODE /DWIN32_LEAN_AND_MEAN /DNOMINMAX /Fe:"%TEMP%\gambiarra-system-audit.exe" tools\system-audit\system-audit.cpp /link advapi32.lib d3d12.lib dxgi.lib ole32.lib powrprof.lib psapi.lib setupapi.lib
"%TEMP%\gambiarra-system-audit.exe"
```

Saída completa: `reports/hardware/etapa-0-t03-cpp-2026-11-29.txt`; dados tabulares: `reports/hardware/etapa-0-t03-cpp-2026-11-29.csv`. O link PCIe não é exposto por DXGI e continua pendente de GPU-Z sob carga. `HwSchMode` ausente não permite afirmar o estado efetivo de HAGS.

## Procedimento reproduzível após desbloqueio

1. Definir `GAMBIARRA_GAME_DIR` para o diretório completo do pacote, sem copiar conteúdo para o repo; conferir EXE e DLLs requeridos.
2. Usar um processo novo, registrar todos os `GAMBIARRA_*` do ambiente pai. Para B-oficial, executar o CMD original nesse terminal e capturar a configuração efetiva do filho; documentar variáveis herdadas que substituíram padrões.
3. Para B-limpo, guardar `$GameDir`/`$GameExe`, remover todas as `GAMBIARRA_*`, verificar que nenhuma restou, e chamar o CLI diretamente com `--no-preset --console series-s --execute`. Não passar por `run-loop.py`.
4. Aplicar limite de 120 s ao processo e seus filhos; separar startup/carregamento do intervalo cronometrado após evidência do primeiro frame com ≥500 draws (`GAMBIARRA_CAPTURE_WORLD` documenta esse marco, mas habilitá-la contamina o B-limpo). A instrumentação de world deve ser externa ou o mundo deve ser confirmado em logs sem adicionar variável.
5. Repetir cada condição três vezes, mesma cena, resolução, console, rota, duração e estado térmico inicial. Coletar frametimes continuamente e telemetria de GPU/CPU/memória/PCIe. Calcular mediana, média, 1% low e P50/P95/P99 dos frametimes somente no intervalo de mundo.
6. Não iniciar teste de GPU-Z em carga nem benchmark enquanto o pacote e o marcador de mundo não estiverem prontos.

## Bloqueios e decisão

- T-00 continua sem corridas e sem métricas; o pacote foi confirmado, mas ainda não há resultados válidos.
- O runner `gambiarra-cli.exe` não foi localizado em `target` nem ao lado do lançador, portanto o CMD oficial ainda não consegue iniciar o jogo.
- Branch informada difere da branch ativa; documento de estudo nomeado não foi encontrado.
- GPU-Z não localizado; link PCIe sob carga não medido. MMAgent permanece sem resultado e HAGS segue indeterminado.
- Sem harness de frametime e sem coleta de telemetria durante `world`.
- Variáveis efetivas do processo oficial não foram capturadas; o CMD documenta apenas defaults e respeita herança.

**Decisão geral: INCONCLUSIVO.** Não há medições suficientes para aprovação/reprovação de desempenho. Não declarar gargalo nem efeito de qualquer uma das 21 opções até completar T-00 a T-03 com evidência e repetir os dois baselines.

