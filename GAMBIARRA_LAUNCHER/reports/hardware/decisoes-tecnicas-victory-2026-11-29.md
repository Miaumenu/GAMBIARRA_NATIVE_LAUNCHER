# Decisões técnicas para VIctory — 2026-11-29

## Resumo executivo

O debate identifica um problema real — desempenho, compatibilidade e trabalho fragmentado — mas mistura três coisas diferentes: execução nativa do processador, tradução da GPU e emulação de console. A decisão recomendada é **continuar o VIctory como uma camada de compatibilidade com CPU nativa e gráficos traduzidos**, provar cada gargalo com medições reproduzíveis e manter um caminho alternativo de emulação como comparação. Não iniciar agora uma linguagem nova, reescrever o motor em C++ ou declarar que o projeto é “nativo real” sem qualificar o termo.

Isso é coerente com a arquitetura que já existe: o executável x86-64 do título roda no processo Windows; imports de console são implementados por HLE; D3D12.X passa para D3D12 do host; shaders RDNA2 são traduzidos para DXIL. “Nativo” aplica-se à execução da CPU, não significa que o jogo inteiro ou sua GPU estejam rodando sem tradução.

## O que a conversa acerta — e o que ainda é hipótese

| Afirmação/ideia | Avaliação | Decisão melhorada |
|---|---|---|
| O projeto atual depende de XCL/Xenia ou de um emulador de terceiros | Não corresponde à arquitetura documentada neste checkout. O VIctory mapeia o executável x86-64 e implementa serviços do console; traduz a camada gráfica. Confirmar sempre contra o commit/build em discussão. | Descrever a arquitetura por camadas; não chamar a solução de emulador integral nem de port integral. |
| “Fazer em C++” ou criar outra linguagem trará desempenho | Linguagem, por si só, não resolve gargalo. Rust e C++ compilam para código nativo; custo pode estar em sincronização, tradução de shaders, chamadas de driver, CPU ou GPU. | Exigir perfil e hipótese mensurável antes de reescrever módulos. Comparar pequenos protótipos equivalentes se houver motivo. |
| Uma build de Xbox/desbloqueio é necessária para conseguir DLLs | A conversa não fornece evidência verificável. DLLs de modo dev não são automaticamente compatíveis com Windows nem provam que a estratégia funciona. | Não basear roadmap em DLLs não identificadas. Registrar nome, origem autorizada, arquitetura, dependências, licença e experimento reproduzível antes de qualquer integração. |
| XCL “está 60% pronto”, menu a 30 FPS e mundo a 5 FPS | Números relatados sem versão, hardware, cena, resolução, configuração ou método. Percentual de shaders traduzidos não é percentual de compatibilidade do jogo. | Tratar como relato, não como baseline. Medir em hardware e cena definidos e separar compilação, CPU, GPU e frame pacing. |
| O processador fica em 100% e não alimenta a GPU | Hipótese plausível, mas uso total da CPU não prova gargalo do thread crítico; pode haver espera, limite de driver, compilação de shader ou GPU limitada. | Medir tempo por thread, GPU busy, fila, stalls, frametime e shader cache quente/frio. Usar build de diagnóstico para causa e release para FPS. |
| Publicar o launcher ajudará o projeto-base ou a comunidade | É uma decisão de governança, não uma conclusão técnica. Publicação pode facilitar revisão e colaboração, mas também expor trabalho incompleto e aumentar suporte. | Publicar somente com escopo, licença, proveniência, política de dados e checklist de release claros. Não ocultar dependências ou apresentar resultados não verificados. |
| Coletar hardware dos jogadores e otimizar para os mais comuns | Pode orientar prioridades, mas exige confiança e dados comparáveis. Coleta automática de logs/configuração pode revelar caminhos, nomes de usuário e dados da máquina. | Tornar envio voluntário, mostrar exatamente o que será enviado, remover identificadores e caminhos pessoais, permitir revisão e exclusão, e publicar métricas agregadas. |
| Dividir equipe em AMD/NVIDIA e CPU/GPU | Especialização ajuda, mas pode criar silos e duplicação. | Organizar por subsistemas e tarefas reproduzíveis; usar matriz de hardware como eixo de validação, com responsáveis e um protocolo comum. |

## Decisões recomendadas

### 1. Fixar a descrição técnica do projeto

Use esta formulação pública, até haver outra arquitetura comprovada:

> “O VIctory executa o código x86-64 do título no Windows e implementa serviços do console. A camada gráfica e os shaders do console são traduzidos para APIs e formatos do PC.”

Evite “nativo real”, “port nativo completo” e “100% compatível”. Eles escondem onde existe tradução e podem induzir usuários a pensar que qualquer GPU ou versão funciona. O fato de o executável principal rodar sem emulação de CPU não elimina HLE, tradução de shaders, diferenças de driver nem incompatibilidades.

### 2. Não trocar a linguagem ou o motor sem um caso de desempenho

Manter Rust como base por enquanto. Uma proposta de C++ deve vir com:

1. um gargalo observado em perfil;
2. um componente isolável e uma interface de comparação;
3. benchmark release repetível no mesmo hardware e cena;
4. ganho acima da variação normal, sem regressão de correção/estabilidade;
5. custo de manutenção, segurança de memória e integração documentado.

Reescrita ampla antes desses dados aumenta risco e atrasa o caminho que já roda. Código C++ existente para probe pode continuar útil para investigar capacidades do driver, sem implicar migração do runtime.

### 3. Fazer um benchmark válido antes de decidir “CPU ou GPU”

O relatório de auditoria local de 29/11/2026 é inconclusivo: o título não abriu, não houve A/B nem coleta de FPS, e a GPU disponível foi identificada como RX 550, não RTX 3070 Ti. Além disso, o release compilou, mas o runtime pediu o Agility SDK; o build de diagnóstico falhou. Logo, não há evidência local para aceitar os números ou a conclusão de gargalo citados na conversa.

Próxima sequência:

1. Corrigir os erros de compilação do perfil `diag` antes de depender de métricas instrumentadas.
2. Definir uma máquina-alvo compatível e confirmar API/shader model, driver, RAM/VRAM e runtime necessários.
3. Usar sempre o mesmo build do jogo, save, cena, resolução e duração; aquecer shaders antes da medição principal.
4. Registrar versão/commit, configuração, FPS mediano e percentis de frametime, uso por thread, GPU busy, VRAM/RAM, stalls e erros.
5. Comparar uma variável por vez; repetir as execuções. Separar diagnóstico (`diag`) da medição de FPS (`release`).
6. Se não houver máquina compatível, marcar o teste como bloqueado por hardware/runtime e não inferir desempenho de outra GPU.

### 4. Manter emulação como controle comparativo, não como decisão emocional

Se houver um emulador funcional e legalmente utilizável, uma comparação pode responder se a camada de compatibilidade própria oferece benefício. Use a mesma máquina, build do título, cena e limite de resolução; registre diferenças de compatibilidade, estabilidade, latência e FPS. O projeto só deve abandonar sua abordagem após comparar custo e resultado, não por frustração com um teste bloqueado.

### 5. Separar objetivos de engenharia e lançamento

- **Engenharia:** compatibilidade, fidelidade visual, estabilidade, desempenho e reprodutibilidade.
- **Launcher:** instalação, detecção de pré-requisitos, configuração, coleta opcional de diagnóstico e atualização.
- **Comunidade:** contribuição, revisão, documentação, suporte e política de publicação.

Não usar a coleta de dados do launcher como substituto de telemetria de desenvolvimento controlada. Para cada contribuição, atribuir responsável, resultado esperado, evidência e condição de encerramento. Um painel de cargos pode ajudar a organizar voluntários, mas deve vir depois da definição de tarefas e permissões.

### 6. Gate de publicação

Antes de publicar qualquer build ou repositório, confirmar:

- origem e licença de cada dependência e componente distribuído;
- que executáveis, dumps, DLLs proprietárias, shaders extraídos e assets do jogo não foram incluídos;
- que o usuário fornece seus próprios arquivos e que a documentação não incentiva obtenção não autorizada;
- descrição correta das limitações e hardware testado;
- consentimento e minimização de dados no launcher;
- logs sem tokens, chaves, nomes/caminhos pessoais ou conteúdo do jogo;
- release reproduzível, instruções de instalação e canal para relatar falhas.

O repositório já tem uma política de assets que proíbe conteúdo do jogo. Ela deve ser tratada como regra de release, inclusive para logs, capturas e artefatos de engenharia reversa.

## Próximas ações priorizadas

| Prioridade | Ação | Critério de conclusão |
|---|---|---|
| P0 | Corrigir e compilar o perfil `diag` | Build de diagnóstico compila no commit registrado. |
| P0 | Estabelecer máquina de teste compatível | Device e runtime criados; hardware/driver registrados; jogo chega a uma cena definida. |
| P1 | Publicar protocolo e baseline de benchmark | Outra pessoa reproduz o cenário e obtém logs comparáveis. |
| P1 | Rodar comparação release/diag e A/B de uma hipótese | Resultados repetidos, com variação e limitações anotadas. |
| P2 | Revisar fluxo de dados do launcher | Coleta desativada por padrão ou opt-in claro, payload revisável e sem identificadores desnecessários. |
| P2 | Decidir modelo de publicação e colaboração | Licenças, escopo, responsáveis, política de assets e processo de contribuição documentados. |

## Conclusão

O melhor próximo passo não é “fazer um port” nem “reescrever em C++” com base nesta conversa. É tornar o teste existente executável e mensurável, corrigir o build de diagnóstico e validar em hardware compatível. Depois, usar os dados para escolher entre otimizar o caminho atual, comparar com emulação ou prototipar uma substituição pontual. Até essa validação, a decisão tecnicamente honesta é **manter a arquitetura atual como hipótese de trabalho e classificar desempenho/viabilidade final como não comprovados neste host**.

## Referências internas consultadas

- `VIctory-NVIDIA/AGENTS.md` — arquitetura, política de assets e comandos de validação.
- `VIctory-NVIDIA/docs/architecture.md` — fluxo de execução, HLE e tradução de shaders.
- `VIctory-NVIDIA/docs/native-graphics-proposal.md` — protótipo e estado da integração gráfica nativa.
- `Vercetti-auditoria-inicial-2026-11-29.md` — build, hardware e tentativa de execução observados neste workspace.
- Texto colado fornecido pelo usuário — falas e propostas discutidas pela equipe.

## Adendo — relatório da Etapa 0 e relato RTX 3050/3060 versus RTX 5090

O relatório da Etapa 0 melhora materialmente o plano de investigação, mas **não acrescenta uma medição de desempenho**: T-00 segue sem as seis corridas e não há captura de frametime no mundo. Ele confirma que o primeiro bloqueio de caminho do pacote veio de um `..` extra; o pacote e o EXE existem. Isso remove uma falsa causa de “jogo ausente”, mas não comprova que o launcher atual consiga iniciar: o `gambiarra-cli.exe` ainda não foi localizado.

O relatório também identifica uma fonte provável de comparação inválida: o CMD preenche apenas variáveis não definidas, o processo herda o ambiente do terminal, e o CLI aplica preset preenchendo chaves vazias. Assim, “mesmo launcher” não garante “mesma configuração”. O B-limpo/B-oficial proposto e a captura do ambiente efetivo são melhorias úteis. Há, porém, uma tensão no próprio protocolo: provar que o primeiro frame mundial ocorreu sem habilitar `GAMBIARRA_CAPTURE_WORLD`, já que essa variável contamina o B-limpo. Antes das corridas, definir um marcador externo ou uma evidência de log que não altere o caminho medido. O exemplo também deve preencher `GAMBIARRA_GAME_DIR` para o CLI se essa for a fonte de `Config.game_dir`; passar apenas caminho absoluto do EXE pode não suprir uma configuração de diretório de jogo ausente.

O relato “funciona na 3050/3060, mas não bem na 5090” é um sinal para investigar compatibilidade e configuração por GPU, porém continua anedótico até haver logs comparáveis. Uma GPU mais rápida não corrige automaticamente gargalo de CPU, sincronização, compilação de shaders, limite de fila, memória ou incompatibilidade de driver. A comparação deve registrar os dois ambientes completos, validar qual adaptador foi escolhido e repetir cenário/configuração/cache/driver/limite de FPS. Primeiro confirmar se “não funciona bem” significa FPS menor, stutter, artefato, falha de inicialização ou instabilidade: são causas e métricas diferentes.

O relatório atualizado torna a próxima decisão mais clara: **não ajustar os 21 switches ainda**. Corrigir/achar o runner, resolver o perfil de diagnóstico conforme necessário, definir um marcador de início do intervalo de mundo sem instrumentação contaminante e então executar o protocolo repetido. A RX 550 do relatório não valida nem invalida a experiência relatada nas RTX; é uma terceira máquina, com Shader Model 6.5 e 2 GiB de VRAM, e serve para registrar um caso de compatibilidade limitado.

### Novos critérios para comparar duas GPUs

Antes de atribuir diferença à GPU, anexar para cada máquina: modelo e ID do adaptador realmente selecionado, driver, CPU, RAM, VRAM/orçamento DXGI, Windows/runtime, resolução, preset e todas as variáveis efetivas, cache frio/quente e logs da mesma cena. Classificar o resultado em inicialização, correção visual, estabilidade, frametime e throughput. Só comparar FPS após ambas alcançarem o mesmo marco de mundo. Um resultado de falha numa 5090 precisa primeiro ser reproduzido com logs e explicado; não presumir que a placa mais potente deva funcionar melhor nem que o projeto precise de otimização específica para cada família antes desse diagnóstico.
## Atualização — testes práticos na base GambiarraLauncher (2026-11-29)

Esta seção acrescenta evidência coletada **depois** do texto acima. A execução foi feita no repositório modificado do usuário, `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\GAMBIARRA_LAUNCHER`, e não no clone upstream `VIctory-NVIDIA`. Portanto, ela atualiza o estado observado deste checkout; não valida outras builds, branches nem placas RTX mencionadas em relatos anteriores.

### O que mudou em relação ao retrato anterior

O texto anterior dizia que o runner não havia sido encontrado e que o perfil `diag` falhara. Depois daquele retrato:

- `cargo build --release --locked -p gambiarra-cli` compilou o runner local.
- `cargo build --profile diag -p gambiarra-cli --features diagnostics`, com `CARGO_PROFILE_DIAG_DEBUG=0`, também compilou (1m35s). Nenhum código-fonte foi alterado para isso.
- O launcher abriu o título depois que o Microsoft D3D12 Agility SDK 1.614.1 foi colocado somente em `%TEMP%`. Hash do pacote e assinatura Authenticode foram verificados; o runtime registrou a versão 614 ativa. Não houve instalação global nem alteração de configuração do Windows.
- O teste confirma inicialização, criação do dispositivo D3D12, apresentação de quadros e entrada virtual. **Não confirma gameplay nem desempenho no mundo.**

Essas correções de estado valem para o GambiarraLauncher local e não apagam os resultados inconclusivos do primeiro relatório: T-00 segue sem corridas válidas.
### Separação em relação ao clone upstream

Antes de o usuário apontar o checkout local, houve uma inspeção separada do clone upstream `VIctory-NVIDIA`, na revisão `f72cec7714aa6d6e274b761fb6fa40bfcf44243b`. O build release daquele clone passou; o build de diagnóstico falhou com nove erros de compilação. Esses resultados pertencem ao clone upstream e **não** descrevem o estado do GambiarraLauncher modificado, no qual release e diagnóstico compilaram. Do clone foi usado somente o script auxiliar de download para obter o Agility SDK Microsoft em `%TEMP%`; não foi transplantado código nem conteúdo do jogo.

### Ambiente efetivamente observado

- Branch `feature/title-patch-sha-gate`, HEAD `0d1a0d2869be1f1630f23f1a1b16f92d3162b643` (`docs: registra auditoria baseline e coleta de hardware`).
- Windows 10 Pro N 22H2, build 19045.6466; AMD Ryzen 7 3700X; 24.488 MiB de RAM.
- Snapshot C++ capturado em `2026-11-29T21:14:26Z`: 9.563 MiB de RAM disponível e commit do sistema em 60% naquele momento; esses valores não são telemetria da corrida.
- Plano de energia `High performance`; pagefile `C:\pagefile.sys`, 24.576 MiB alocados, 1.876 MiB em uso e pico 5.331 MiB.
- HAGS aparece como `not-configured` (valor de registro ausente); isso não determina o estado efetivo. Geração/largura PCIe não foram medidas; DXGI não as forneceu e GPU-Z sob carga ficou pendente.
- GPU escolhida pelo audit C++: Radeon RX550/550 Series, 2.027 MiB dedicados, driver 31.0.12029.10015 (2022-11-30), wave lanes 64, shader model máximo 6.5 e mesh shader tier 0.
- Isso não é a RTX 3070 Ti descrita em um dos briefings nem valida os relatos sobre RTX 3050/3060/5090. O CLI/runtime deste checkout continua sendo Rust; `tools/system-audit/system-audit.cpp` e `tools/gpu-probe/d3d12-capabilities.cpp` foram usados para auditoria, sem migração do motor para C++.
- O dump permaneceu no link local `C:\Users\X\Desktop\MEU PROPIO LAUNCHER\game-dump`. Não copiei nem alterei conteúdo do jogo.

### Execuções práticas

| Execução | Resultado observado |
|---|---|
| Release sem Agility SDK | O runtime avisou que `D3D12Core.dll` faltava e o título caiu com `0xC0000005`, leitura de `0x68` não mapeado. |
| Release com SDK, sem entrada | Dispositivo e presents funcionaram. Log repetiu aproximadamente 30 FPS e 19 draws/frame por cerca de 2 minutos, mas não houve marcador de mundo. |
| Release com `GAMBIARRA_KEYS=30:Enter,40:Enter` | A janela recebeu título `Americas | GambiarraLauncher`; foram vistos 20 draws/frame e uma recusa de pipeline compute `0x80070057`. Continuou sem mundo. |
| Harness sem `GAMBIARRA_GAME_DIR` | Encerrou em 1s por caminho de jogo ausente (`reading game_scarlett_master.exe`, erro 2). Corrigi o caminho para o dump vinculado; isso foi erro de configuração do teste, não falha do launcher. |
| Harness de diagnóstico corrigido | Host D3D12/wave lanes prontos em ~2s, primeiro present em ~2,4s e início de pipelines em ~3,2s. Menus ficaram em ~30 FPS e 4–20 draws/frame. O log registrou duas recusas de pipeline, incluindo `0x80070057`. Sem frame de mundo. |
| Navegação interativa no perfil diag | A entrada por arquivo virtual avançou o seletor local `Player A`, páginas `Navigation Experience`, `UI Text Size`, `Subtitles`, calibração de brilho (padrão 15), `Finish Setup?` e avisos legais. Chegou à tela `Rockstar Games Legal Terms & Policies`. As caixas Privacy Policy e Terms of Service estavam desmarcadas e Confirm desabilitado. Parei e fechei o processo antes de qualquer aceite. |

O jogo pediu 1920×1080; o host ajustou a janela para 1848×1040. Nas telas de menu, o título reportou em geral 30 FPS (33,3 ms/quadro), com até 50 draws/frame na etapa dos avisos legais. Esses números pertencem à configuração/menu: **não são FPS de gameplay e não contam como baseline**.

### Falhas e limites novos

- **Pipeline compute recusado:** `The parameter is incorrect. (0x80070057)`, shader `068c90badc86f1fd`. O menu continuou renderizando; o impacto sobre o mundo não foi testado.
- **Uma execução de diagnóstico caiu com `0x80000003` após 6,4s.** O título tentou enviar um minidump de 15.650.253 bytes para `submit.backtrace.io`; o HLE registrou `HTTP connection blocked`. Não houve envio observado.
- O crash ocorreu enquanto havia dois processos de teste antigos ativos, deixados pelo `scripts/run-loop.py` após timeout/fatal. Encerrei os processos manualmente. A coincidência pode ter contribuído para pressão de memória, mas não prova a causa do `0x80000003`.
- O resumo do harness marcou `mesh_missing` ao encontrar `host Shader Model 6.6 support supported=true`: o regex é amplo demais e gera falso positivo. O audit C++ continua reportando shader model 6.5/mesh tier 0 na RX550; a linha do runtime não basta para afirmar suporte físico a mesh shader.
- Quando `GAMBIARRA_CAPTURE` foi redirecionado para `%TEMP%`, o resumo do harness mostrou `frames: 0` apesar de as capturas terem sido gravadas fora do diretório padrão. A corrida corrigida gerou 137 eventos `frame_saved`; a pasta temporária continha 232 PNGs e 478 arquivos de operações. Inspecionei as imagens e removi somente as pastas `frames`. Os logs do harness permanecem em `target/run-loop` (árvore ignorada pelo Git); o log interativo, dados/cache e SDK permanecem em `%TEMP%`. Nenhum dump, asset ou captura foi incluído no repositório. Nos timeouts observados, o harness reportou 20s além do timeout nominal e deixou processos ativos; validar PID e tempo real nas próximas corridas.

### Status revisado das decisões

1. **Arquitetura e linguagem:** manter o runtime atual como base de trabalho. A preferência por C++ foi atendida nas sondas/auditoria existentes; os testes não oferecem evidência para reescrever o runtime. Um protótipo C++ ainda exigiria perfil e comparação controlada.
2. **Compatibilidade:** confirmada parcialmente no host RX550: criação do device, presents e navegação até termos. Compatibilidade do mundo 3D não comprovada.
3. **Gargalo CPU versus GPU:** continua hipótese. 30 FPS em menu não identifica o gargalo; não medimos gameplay, GPU busy comparável, frametime do mundo nem T-01/T-02.
4. **RTX e outros hosts:** nenhuma conclusão. Não extrapolar do RX550 para RTX 3070 Ti, 3050/3060 ou 5090.
5. **Coleta/release:** o crash tentou transmitir telemetria/minidump e foi bloqueado nesta execução. Manter a regra de coleta voluntária, minimizada e revisável; revisar o fluxo de crash antes de publicar builds.
6. **Próximo gate:** o usuário precisa ler e aceitar pessoalmente os termos do jogo. Depois, repetir o lançamento sem replay de `keys.txt`, confirmar o primeiro frame com pelo menos 500 draws e só então executar 3 × 120s no mundo, separando release de diagnóstico e registrando preset/variáveis efetivas.

O relatório detalhado de execução está em [`teste-pratico-gambiarra-launcher-2026-11-29.md`](./teste-pratico-gambiarra-launcher-2026-11-29.md). Os logs resumidos do harness permanecem em `target/run-loop/20261129-184903-pratica-confirmacao-caminho-corrigido/`, `target/run-loop/20261129-185156-pratica-tutorial-continua/` e `target/run-loop/20261129-185432-pratica-tutorial-proxima-pagina/`; o log interativo final está em `%TEMP%\gambiarra-interactive-20261129-190500\`.



