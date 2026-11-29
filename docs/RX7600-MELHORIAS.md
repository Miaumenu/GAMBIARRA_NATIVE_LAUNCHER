# RX 7600 — melhorias aplicáveis

Somente a máquina do autor: RX 7600 de 8 GB, Ryzen 5 5500 e 16 GB de RAM. Os números citados vêm de sessões publicadas do fork Irmandade, em hardware diferente, e **não** são medição desta RX 7600. Nenhum executável, dump, log bruto, caminho pessoal ou hash longo entrou no repositório.

## A máquina

| Campo | Valor |
|---|---|
| GPU | AMD Radeon RX 7600, 8 GB, RDNA3 |
| CPU | Ryzen 5 5500 (6 núcleos, 12 threads) |
| RAM | 16 GB |
| Driver | Não informado |
| Windows | Não informado |
| Capacidades consultadas | Ainda não: falta `d3d12-capabilities.exe` |
| Medição própria | Ainda não: sem FPS, sem estágio, sem log |

## O limite aqui é a RAM

- O título pede de 21 a 23 GB de memória. Com 16 GB, o sistema pagina e o fork entra em modo de economia.
- Abaixo de 3 GB livres, há relato de 4–9 fps em qualquer cena, independente do ajuste.
- Sessões externas com o mesmo processador relataram entre 0,2 e 2 GB de memória livre.
- Sessões publicadas do fork em RDNA3 com mais memória chegaram a 40–46 GB de memória privada; mesmo assim, em rua com muitos carros e pessoas ficaram entre 6 e 10 fps.
- Fechar navegador e Discord, em uma sessão externa, levou uma cena leve de 13,8 para 16,5 fps.
- Configuração não tira 25–30 fps: o piso é a thread única que prepara envios e a memória disponível.

## Especificidades desta placa

| Item | Situação | O que testar |
|---|---|---|
| Perfis com upscaling proprietário | Não se aplicam a esta placa | Usar o perfil sem upscaling; ele não foi testado em AMD pela fonte |
| Series S com DLL do upscaler recusada | Há relato de divisão por zero e o jogo fecha; sem correção | Testar o modo Series X em 1080p e conferir se cabe em 8 GB de VRAM e 16 GB de RAM |
| Compilador do driver | Falha em pipelines de índices 51368–51420 | O fork contorna pulando os pipelines listados em `warm-bad.txt` durante o preparo |
| Vidros listrados | Hipótese emAMD | Testar a chave que desliga a correção de onda larga na água (`WATER_WIDE=0`) |
| Vegetação roxa / tom magenta | Visto no Series S; o modo Series X em 1080p corrigiu em sessão externa | No Series S, ligar o filtro do tom magenta da luz indireta; no fork, existe filtro vindo de outro fork para a sonda de luz |
| Água branca e opaca | Corrigida no fork ao liberar cinco shaders de computação para ondas de 32 | RDNA3 também usa ondas de 32, mas sem medição nesta placa |
| DLLs FidelityFX incluídas no pacote | upscaler, geração de quadros, denoiser e radiance cache | Não testadas em AMD pela fonte; caminho a testar, não resultado |
| Portes de constantes e descritores | Sem dado para esta placa; alguns conflitam com mudanças no código | Não assumir que valem em RDNA3; medir antes |

## Ajustes do launcher 8 GB que valem testar

| Ajuste | Valor | Observação nesta máquina |
|---|---|---|
| Espera por pipeline | 24 ms | Evita travar o quadro enquanto o driver compila |
| Orçamento de texturas | 768 MB | Reduz memória travada; importante com 16 GB |
| Memória "inplace" | 1024 MB | Menos memória do título residente |
| Janelas de memória | 1024 KB | Janelas de 1 MiB em vez de 4 MiB |
| Buffers grandes na placa | 2048 MB, mínimo 1024 KB | Com 512 MB a placa esperava 131–147 ms; começar baixo, VRAM é 8 GB |
| Reserva para alvos de desenho | 2304 MB | Medido em Series S a 1080p; conferir o consumo real antes de fixar |
| Sincronização do heap adiantada | ligado | Espera da thread central caiu de 12,3 ms para 0,02 ms em sessão externa |
| Comparação de páginas não vigiadas | ligado | Envio caiu de ~50 para ~30 MB por quadro; ganho de fps não isolado |
| Níveis de mipmap sob demanda | desligado no launcher v6 | O caminho reservado foi corrigido depois; testar separadamente |
| Devolução antecipada de descritores | desligado | Testado uma vez: sem defeito e sem ganho medido |
| Livro de pipelines | ligado | Permite criar os pipelines antes de jogar, com o jogo fechado |
| Threads auxiliares | valores originais | Ryzen 5 5500 tem 12 threads: **não** usar os valores de 10 threads com espera ativa, que são só para CPUs com 16 threads ou mais |
| Aviso de RAM | ligado | Avisa abaixo de 24 GB livres; aqui sempre avisa |

## Ordem sugerida de teste, uma variável por sessão

1. Confirmar capacidades com `d3d12-capabilities.exe` e traduzir com `gambiarra-cli.exe translate --list`.
2. Medir com os ajustes básicos e 5 GB ou mais de RAM livre; anotar a RAM livre em cada amostra.
3. Testar Series S com filtro magenta; se fechar, tentar Series X em 1080p.
4. Testar a chave da água para vidros listrados.
5. Testar o preparo de pipelines com o jogo fechado e ver se some a espera do driver.
6. Só então mexer em texturas e buffers, comparando por faixa de desenhos por quadro.

## O que não se aplica ou já foi descartado

- Números de outras placas, outros executáveis: não são desta máquina.
- Perfis com upscaling proprietário e geração de quadros desse tipo.
- Perfil Series X em 4K: quase toda a VRAM de 8 GB e 7,4 fps em sessão externa.
- Mais threads de pouso, mais threads de lista, mais threads largas e envio separado: sem ganho ou pior.
- Write watch agressivo em blocos grandes: reduziu o envio, mas quebrou imagem, luz, reflexos, sombras e física.
- Janelas na placa, heap maior que o driver aceita, curva de cor quantizada e conteúdo das tabelas de cor como causa dos degraus.

## O que não entra

Executáveis, pacotes, dumps, arquivos do título, logs brutos, hashes longos, chaves, tokens e caminhos pessoais.

Fonte: documentos locais do fork Irmandade e do pacote de 28/11, lidos sem executar binários.
