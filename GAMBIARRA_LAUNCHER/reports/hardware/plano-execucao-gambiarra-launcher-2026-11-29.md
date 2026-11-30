# Plano de execução — GambiarraLauncher — revisado em 2026-11-29

## Objetivo

Chegar a medições reproduzíveis no mundo, explicar as falhas observadas e só depois escolher uma otimização. O estado atual é **inconclusivo para FPS de gameplay**: o launcher cria device e apresenta menus, mas ainda não foi observado o primeiro frame de mundo com 500+ draws.

## Estado de partida

- Base local: `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\GAMBIARRA_LAUNCHER`, branch `feature/title-patch-sha-gate`, HEAD `0d1a0d2869be1f1630f23f1a1b16f92d3162b643`.
- Release e perfil `diag` compilam. O runtime é Rust; as auditorias/probes de sistema existentes são C++.
- Host real: Windows 10 Pro N, Ryzen 7 3700X, 24 GiB RAM, RX550 2 GiB, SM 6.5, wave64, mesh shader tier 0. Relatos RTX não são evidência deste host.
- O Agility SDK 1.614.1 está validado em `%TEMP%`; precisa ser apontado de forma idêntica nos testes que dependem dele.
- O título chegou a Rockstar Games Legal Terms & Policies. As caixas ficaram desmarcadas e o processo foi encerrado. Houve aproximadamente 30 FPS nos menus; esse número não é benchmark do mundo.
- `scripts/run-loop.py` deixou processos ativos após timeout/fatal e seu resumo divergiu das capturas redirecionadas. Não usar em corridas longas até corrigir e validar a limpeza.

## Regras do protocolo

1. O usuário lê e aceita pessoalmente os termos do jogo. Nenhum teste automatiza caixas ou botão Confirm.
2. `diag` localiza problemas; `release` mede desempenho. Não misturar capturas, DRED, timing ou debug layer em uma condição de FPS sem aplicar exatamente a mesma instrumentação à outra.
3. Não extrapolar resultados da RX550 para RTX 3070 Ti, RTX 3050/3060 ou RTX 5090.
4. Não reescrever o runtime em C++ sem um hotspot medido. Continuar usando C++ para probes/auditoria de hardware.
5. Dump, assets e capturas do jogo permanecem fora do Git. Crash/minidump não é enviado; a execução anterior tentou upload e foi bloqueada.

## Fase 0 — Termos e perfil de teste

**Responsável pela decisão legal: usuário.**

1. O usuário lê e aceita os termos diretamente no jogo.
2. Reabrir sem `GAMBIARRA_KEYS_FILE` e sem replay do `keys.txt`, que contém entradas da navegação anterior.
3. Usar um perfil isolado de dados/cache, com o mesmo estado de configuração para as condições A/B. Se for necessário preparar novamente o perfil, repetir a navegação sem automatizar qualquer aceite legal.
4. Manter o Agility SDK e o caminho do dump iguais em todas as condições. Não alterar HAGS, energia, pagefile, driver ou overclock.

**Gate:** o título passa dos termos/configuração inicial e entra numa cena jogável. Se parar em aviso, menu ou crash, classificar como falha de inicialização; não começar cronômetro de gameplay.

## Fase 1 — Harness sem órfãos e com relatório coerente

1. Ajustar `scripts/run-loop.py` para gerenciar a árvore de processos com mecanismo confiável no Windows (por exemplo, Job Object), aplicar timeout, esperar o encerramento e confirmar que nenhum processo daquela corrida permaneceu ativo.
2. Validar o caminho de timeout/fatal com um processo descartável controlado antes de usar o harness no jogo. Registrar timeout solicitado, tempo real e PID(s) encerrados.
3. Fazer o relatório procurar capturas no caminho efetivamente configurado. Se `GAMBIARRA_CAPTURE` apontar para `%TEMP%`, a contagem deve refletir esse caminho em vez de dizer `frames: 0`.
4. Em cada execução registrar commit, hash do runner/título, GPU/LUID escolhido, console, resolução solicitada e efetiva, preset, política de cache e variáveis efetivas. Sanitizar nomes/caminhos pessoais antes de compartilhar logs.
5. Criar a pasta de captura dentro de um diretório temporário nominal da corrida e apagar somente essa pasta ao concluir; nunca limpar `target` ou diretórios de usuário de forma ampla.

**Gate:** timeout e fatal deixam zero processos de teste ativos; o sumário coincide com os logs e artefatos existentes.

## Fase 2 — Confirmar mundo e fechar o diagnóstico técnico

1. Após a fase 0, fazer uma corrida curta `diag`. Usar `GAMBIARRA_CAPTURE_WORLD=1` apenas nessa etapa para observar o evento do primeiro frame com pelo menos 500 draws.
2. Cross-validar o marcador com uma leitura externa do título da janela (FPS/draws) ou outra observação que não altere o processo. O título de janela visto anteriormente mostrava draws agregados; **não o tratar como marcador exato** até compará-lo com o evento de 500 draws do `diag`.
3. Investigar a recusa compute `0x80070057`, shader `068c90badc86f1fd`: verificar se reaparece no mundo, se há pipelines ausentes e se ocorre device removal/TDR.
4. Resolver a discrepância entre `Shader Model 6.6 support supported=true` no log e o probe C++ da RX550 (SM 6.5, mesh tier 0). Corrigir o classificador `mesh_missing` para não considerar `supported=true` como ausência de recurso.
5. Se reaparecer `0x80000003`, confirmar primeiro que não existem processos antigos, preservar o log local e manter qualquer envio de crash bloqueado. Não enviar minidumps automaticamente.

**Gate:** marcador de mundo cruzado com evidência independente e processo limpo ao final. Se o mundo não for alcançado, parar a cadeia de benchmark e registrar o bloqueio com causa observável.

## Fase 3 — Congelar a matriz B-limpo/B-oficial

Antes de cronometrar, salvar uma folha com os valores efetivos das variáveis relevantes. O CMD oficial usa `if not defined`, herda valores do terminal e pode aplicar um conjunto de defaults; portanto, o nome da condição sozinho não define sua configuração.

- **B-limpo:** release executado diretamente com `--no-preset` e sem switches de otimização `GAMBIARRA_*`. Manter constantes e documentar os requisitos operacionais inevitáveis — caminho do jogo, SDK, dados/cache, console e resolução.
- **B-oficial:** `GambiarraLauncher.cmd` original. Capturar quais defaults foram herdados ou substituídos por variáveis preexistentes.
- Para ambas: mesmo runner base, build do título, perfil/save, preset/resolução-alvo definidos, console `series-s`, estado térmico e política de cache. Não usar `GAMBIARRA_CAPTURE`, `GAMBIARRA_CAPTURE_WORLD`, DRED ou GPU timing no release medido.
- A comparação B-limpo/B-oficial mede o **pacote de defaults como conjunto**; não atribui diferença a um switch específico. Só depois do A/B, investigar otimizações variando uma variável por vez.
- Não definir `GAMBIARRA_LOG=info` em apenas uma condição. Preferir o marcador externo já validado; se o nível de log for necessário, manter exatamente igual nos dois lados e documentá-lo.
- Registrar como os ~30 FPS observados se relacionam a cap/vsync/apresentação antes de interpretar o resultado; não mudar o limite durante as seis corridas.

**Gate:** configurações efetivas comparáveis, marcador disponível sem instrumentação desigual e regra de cache/aquecimento escrita antes dos resultados.

## Fase 4 — T-00: seis corridas em gameplay

1. Fixar uma cena/save e uma rota/câmera repetível. Se movimento do jogador não for necessário, usar uma cena estática; caso seja, registrar a sequência de entradas.
2. Aquecer o cache de shaders antes da janela medida. Registrar startup e aquecimento separadamente. Usar a mesma política de cache para B-limpo e B-oficial.
3. Executar **3 × 120 s B-limpo** e **3 × 120 s B-oficial**. O cronômetro começa após confirmação do mundo (≥500 draws), nunca em menus/loading.
4. Marcar uma corrida como inválida se não atingir o mundo, tiver crash/TDR, perder a cena definida ou deixar processo órfão. Não substituir FPS de gameplay por FPS de menu.
5. Por corrida, salvar frametimes contínuos, FPS médio/mediano, 1% low e P50/P95/P99 de frametime; anotar stalls, quedas, erros e startup. Definir antes uma tolerância de dispersão entre repetições — sugestão inicial: se medianas diferirem mais de 5%, investigar a variação e acrescentar repetições antes de concluir.

**Gate:** seis corridas válidas e mesma cena/rota/configuração. Publicar dispersão e limitações junto aos números, sem selecionar apenas a melhor execução.

## Fase 5 — T-01/T-02 e identificação do gargalo

- **T-01:** durante uma corrida mundial comparável, PerfMon com amostragem fixa (por exemplo, 1 s): CPU por thread/processo, GPU busy por engine, VRAM dedicada/compartilhada, RAM/commit, clocks, temperatura e frametime.
- **T-02:** GPU-Z registrando geração/largura PCIe sob carga. DXGI não forneceu link speed/width; não usar `nvidia-smi` nesta RX550.
- Repetir audit C++ próximo ao início e ao fim do grupo de medições. `HwSchMode` ausente mantém HAGS indeterminado; não alterar configuração do Windows durante o baseline.
- Sincronizar telemetria com o intervalo de 120 s do mundo. Uso total da CPU, FPS de menu ou uma leitura isolada não identifica gargalo.

**Gate:** frametime e telemetria da mesma janela de gameplay, mais leitura PCIe sob carga, ou ausência documentada da medição e respectiva causa.

## Fase 6 — Otimização e decisão sobre C++

1. Formular uma hipótese a partir do perfil (CPU crítica, GPU, fila, shader/pipeline, memória ou driver).
2. Alterar um switch por vez e comparar release com o baseline; usar `diag` só para explicar mecanismo. Repetir as corridas com o mesmo protocolo.
3. Manter Rust como referência. Se houver hotspot isolável de CPU, criar um protótipo C++ pequeno atrás de interface comparável; não iniciar reescrita ampla.
4. Exigir ganho acima da variação medida, sem regressão visual/estabilidade/compatibilidade, e registrar custo de integração/manutenção.
5. Comparação com emulação fica opcional e só ocorre com alternativa funcional e legalmente utilizável, na mesma máquina/cena/resolução.

**Gate:** decisão documentada de manter, otimizar pontualmente, prototipar C++ ou comparar com outra implementação, com evidência reproduzível.

## Gate de publicação e dados

Antes de distribuir builds, validar licenças/proveniência, excluir dump/assets/shaders proprietários, sanitizar logs e definir claramente crash reporting. A tentativa de minidump foi bloqueada nesta sessão; não transformar isso em telemetria de release sem política e consentimento explícitos.

## Critério final de sucesso

Desempenho/viabilidade só será declarado comprovado quando houver mundo confirmado, seis corridas T-00 válidas, T-01/T-02 sincronizados ou limitações explicitadas, harness sem órfãos e reprodução por outra pessoa. Até lá, status permanece **inconclusivo para FPS no mundo**.

## Avaliação do plano complementar de port nativo — 2026-11-29

O material é **útil como referência técnica para uma trilha exploratória de memória e compatibilidade**, mas não altera o objetivo nem os gates do benchmark deste plano. O Five Star Recomp documenta análise do executável (`fivestar exe analyze`), ferramentas de memória/loader e tradução de D3D12.X; o estado publicado ainda relata que a carga do mundo para por memória corrompida. Portanto, é um roteiro de pesquisa e comparação, não uma solução já comprovada para o GambiarraLauncher.

### O que aproveitar

1. Antes de mexer no runtime, produzir um relatório do PE/imports e mapear chamadas e regiões de memória requeridas pelo executável. Conferir no checkout usado se o nome exato do projeto de testes `FiveStar.Loader.Tests` existe; a documentação pública também oferece `dotnet test` para a solução inteira.
2. Criar um experimento sintético em C++ para alocação, commit, leitura/escrita, alinhamento, limites e liberação; depois comparar o comportamento observado com o shim de memória já usado pelo GambiarraLauncher.
3. Tratar endereços virtuais da CPU e GPU como espaços distintos. A documentação D3D12 define `D3D12_GPU_VIRTUAL_ADDRESS` como endereço virtual de GPU; a tabela console VA ↔ GPU VA precisa de testes próprios para recursos, descritores e acessos de shader.
4. Avaliar `VirtualAlloc2` e placeholders somente após obter do executável os intervalos e alinhamentos necessários. As APIs do Windows oferecem reserva/alinhamento e substituição de placeholders, mas isso por si só não demonstra que reproduz a semântica de memória do console.

### Limites e decisões

- O texto anexado descreve outro ambiente (`D:\GTA5`, 21 GB livres) e um snapshot de 25.896 shaders. O README consultado do Five Star Recomp informa 25.908 programas e exige mais de 100 GB para o setup completo; esses valores dependem da versão e do caminho de trabalho. Não aplicar a exigência de espaço, nem mover/apagar arquivos, antes de conferir o executável, a versão da ferramenta e o disco usados nesta máquina.
- A trilha completa proposta (reimplementar APIs do console, gráficos e conversão de assets) é um port de grande porte. Mantê-la como pesquisa opcional; não a inserir no baseline de FPS nem iniciar uma reescrita do launcher por causa dela.
- Five Star Recomp é C#/.NET e tem licença GPL-3.0-or-later. Para respeitar a preferência do projeto por C++, usar o documento como referência; qualquer protótipo novo na base Gambiarra deve ser C++ e qualquer código externo só pode ser incorporado após revisão de licença e proveniência.
- O plano complementar menciona GTA VI 1.0.2.1/TitleId `7952987A`; confirmar que o executável e o dump locais correspondem a essa identificação antes de usar os relatórios como evidência.

**Decisão:** incluir análise estática e teste sintético de memória como investigação posterior ao diagnóstico reproduzível da Fase 2. Se a falha de memória reaparecer ao carregar o mundo, priorizar essa investigação; ela não substitui a confirmação de gameplay nem as seis corridas T-00.

## Avaliação do relatório Victory-580Legend para AMD Polaris — 2026-11-29

O PDF recebido documenta uma investigação comunitária em uma Radeon RX 580 de 8 GB (Polaris/GFX8, Wave64), por uma rota D3D12 → VKD3D-Proton → Vulkan AMD. O relatório informa a referência `polaris-memory` / `877e168`, mas avisa que ela pode não ser o commit mais recente. O próprio documento declara que não houve auditoria direta do repositório nem reprodução independente. Tratar todo resultado abaixo como relato externo, não como teste do GambiarraLauncher.

### O que acrescenta à investigação

- A imagem do relatório mostra geometria, vegetação, água e interface parcialmente renderizadas, com áreas escuras e albedo incompleto. Um overlay isolado indica 2,3 FPS (437,8 ms) e 6.135 draws; não é benchmark controlado nem pode ser comparado ao host RX 550 deste plano.
- O relatório separa reserva lógica, orçamento do sistema, residência e memória física. Uma reserva adaptativa que aparece como 256 MB em um log não prova que 2.816 MB de VRAM foram liberados. Outro log reporta 8.167 / 7.368 MB; sem alocador categorizado, o uso excessivo e a causa do desempenho continuam sem isolamento.
- A hipótese de streaming é testável por estados separados de recurso: aguardando dados, dados prontos, upload enfileirado e residente. Contagem de slots pendentes, sozinha, não prova falta de VRAM.
- O relatório invalida sondas de registradores coletadas após desvios; recomenda observar operandos/resultados na instrução e lane que realmente os consome. Validar qualquer ferramenta de cobertura ou sonda em shaders sintéticos antes de confiar no jogo.
- A hipótese de corrupção durante BVH/Wave32↔Wave64 continua em aberto. O próximo dado útil é a primeira escrita inválida determinística, com origem, tamanho e limite da alocação; aumentar buffers ou zerar valores infinitos não demonstra correção.

### Limite de transferência

O host deste plano é uma RX 550 de 2 GB em Windows/D3D12; o PDF é de RX 580 de 8 GB e caminho via Vulkan. Há também uma nota interna anterior de tela 3D branco/preto na RX 550, enquanto o teste controlado de 29/11/2026 descrito aqui parou nos termos do jogo. São evidências de épocas e contextos diferentes: a observação anterior não foi reproduzida nessa corrida controlada, e os números/flags do PDF não devem ser aplicados diretamente ao launcher local.

**Decisão:** usar o PDF como referência para separar cobertura/albedo, dados de textura/mips, residência/orçamento, instrumentação de shaders e corrupção de memória. Se uma cena jogável for reproduzida neste checkout, instrumentar primeiro e variar uma hipótese por vez. Não declarar causa raiz nem portar uma correção até obter reprodução local e um teste que falhe antes e passe depois da mudança.

## Referências

- [`decisoes-tecnicas-victory-2026-11-29.md`](./decisoes-tecnicas-victory-2026-11-29.md)
- [`teste-pratico-gambiarra-launcher-2026-11-29.md`](./teste-pratico-gambiarra-launcher-2026-11-29.md)
- [`etapa-0-auditoria-baseline-2026-11-29.md`](./etapa-0-auditoria-baseline-2026-11-29.md)
- [Five Star Recomp — README e estado publicado](https://github.com/ThatRecompDev/five-star-recomp)
- [Microsoft Learn — VirtualAlloc2](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc2)
- [Microsoft Learn — MapViewOfFile3](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile3)
- [Microsoft Learn — D3D12_GPU_VIRTUAL_ADDRESS](https://learn.microsoft.com/en-us/windows/win32/direct3d12/d3d12_gpu_virtual_address)
- Relatório comunitário recebido: `victory-580Legend_relatorio_tecnico.pdf` (edição 01, 29/11/2026; resultados não reproduzidos localmente).
- [Diagnóstico Polaris: renderização, memória e shaders](../../docs/diagnostico-polaris-renderizacao-memoria.md)
