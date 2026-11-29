# RX 7600 — melhorias aplicáveis

Tudo o que os forks mediram e que pode servir na RX 7600 do autor deste repositório. É referência externa: os números vêm de outras máquinas e de outros executáveis, não do GambiarraLauncher nem desta RX 7600. Nenhum executável, dump, log bruto, caminho pessoal ou hash longo entrou no repositório.

## A máquina

| Campo | Valor |
|---|---|
| GPU | AMD Radeon RX 7600, 8 GB, RDNA3 |
| CPU | Ryzen 5 5500 (6 núcleos, 12 threads) |
| RAM | 16 GB |
| Capacidades consultadas | Ainda não: falta `d3d12-capabilities.exe` |
| Medição própria | Ainda não: sem FPS, sem estágio, sem log |
| Sistemas de referência | RTX 3070 Ti 8 GB + i9-10900K + 32 GB; RX 7900 XTX 24 GB + i9-12900K + 64 GB; RX 9060 XT + Ryzen 5 5500; RTX 3060 Ti + Ryzen 5 7600 + 16 GB |

## O limite aqui é a RAM, não a placa

- O título pede de 21 a 23 GB de RAM. Com 16 GB, o sistema pagina e o fork entra em modo de economia.
- Abaixo de 3 GB livres, há relato de 4–9 fps em qualquer cena, independente do ajuste.
- Um testador com RX 9060 XT e Ryzen 5 5500 relatou entre 0,2 e 2 GB livres.
- A referência RDNA3 com RX 7900 XTX usava 40–46 GB de memória privada e recomendava 64 GB; mesmo assim, em rua com muitos carros e pessoas ficava em 6–10 fps.
- Fechar navegador e Discord, em outra máquina, levou uma cena leve de 13,8 para 16,5 fps.
- Configuração não tira 25–30 fps: o piso é a thread única que prepara envios e a memória.

## O que é específico de AMD / RDNA3

| Item | Situação | O que fazer |
|---|---|---|
| DLSS | Exclusivo de NVIDIA | Os perfis `sd`, `sdb` e `x` do pacote de 28/11 não se aplicam. O perfil dele para AMD é `s` (Series S sem DLSS), sem medição em AMD pela fonte. |
| Series S com DLL do upscaler recusada | Relato em RX 9060 XT: divisão por zero e o jogo fecha. Sem correção. | Testar o modo Series X em 1080p do fork; conferir se cabe em 8 GB de VRAM e 16 GB de RAM. |
| Compilador do driver AMD | Falha nos pipelines de índices 51368–51420. | Contornado no fork: o preparo pula os pipelines listados em `warm-bad.txt`. |
| Vidros listrados | Hipótese em AMD. | Testar a chave que desliga a correção de onda larga na água (`WATER_WIDE=0`). |
| Vegetação roxa / tom magenta | Visto em Series S; o modo Series X em 1080p corrigiu na máquina de referência. | No Series S, ligar o filtro do tom magenta da luz indireta; no fork, existe também um filtro vindo de outro fork para a sonda de luz. |
| Água branca e opaca | Corrigida no fork ao liberar cinco shaders de computação para ondas de 32. | RDNA3 também usa ondas de 32, mas não há medição na RX 7600. |
| DLLs FidelityFX | O pacote de 28/11 traz upscaler, geração de quadros, denoiser e radiance cache da AMD. | Não testadas em AMD pela fonte. Servem como caminho a testar, não como resultado. |
| Portes de constantes e descritores | Alguns são exclusivos de NVIDIA e outros conflitam com mudanças no código. | Não assumir que valem em RDNA3; medir antes. |

## Ajustes do launcher 8 GB que valem testar na RX 7600

| Ajuste | Valor | Observação para esta máquina |
|---|---|---|
| Espera por pipeline | 24 ms | Evita travar o quadro enquanto o driver compila; muito importante com driver AMD. |
| Orçamento de texturas | 768 MB | Reduz memória travada; pode ajudar com 16 GB. |
| Memória "inplace" | 1024 MB | Menos memória do título residente. |
| Janelas de memória | 1024 KB | Janelas de 1 MiB em vez de 4 MiB. |
| Buffers grandes na placa | 2048 MB, mínimo 1024 KB | Com 512 MB a placa esperava 131–147 ms. Na RX 7600 começar baixo: VRAM é 8 GB. |
| Reserva para alvos de desenho | 2304 MB | Medido em Series S a 1080p; conferir o consumo real antes de fixar. |
| Sincronização do heap adiantada | ligado | Espera da thread central caiu de 12,3 ms para 0,02 ms em outra máquina. |
| Comparação de páginas não vigiadas | ligado | Envio caiu de ~50 para ~30 MB por quadro; ganho de fps não isolado. |
| Níveis de mipmap sob demanda | desligado no launcher v6 | O caminho reservado foi corrigido depois; testar separadamente, um ajuste por sessão. |
| Devolução antecipada de descritores | desligado | Testado uma vez: sem defeito e sem ganho medido. |
| Livro de pipelines | ligado | Permite criar os pipelines antes de jogar, com o jogo fechado. |
| Threads auxiliares | valores originais | O Ryzen 5 5500 tem 12 threads: **não** usar os valores de 10 threads com espera ativa, que são só para CPUs com 16 threads ou mais. |
| Aviso de RAM | ligado | Avisa quando há menos de 24 GB livres; aqui sempre vai avisar. |

## Ordem sugerida de teste, uma variável por sessão

1. Confirmar capacidades com `d3d12-capabilities.exe` e traduzir com `gambiarra-cli.exe translate --list`.
2. Medir com os ajustes básicos e 5 GB ou mais de RAM livre; anotar a RAM livre em cada amostra.
3. Testar o modo Series S com filtro magenta; se fechar, tentar Series X em 1080p.
4. Testar a chave da água para vidros listrados.
5. Testar o preparo de pipelines com o jogo fechado e ver se some a espera do driver.
6. Só então mexer em texturas e buffers, comparando por faixa de desenhos por quadro.

## O que não se aplica ou já foi descartado

- FPS da RTX 3070 Ti e o relato da RTX 5090: outras placas, outros executáveis.
- DLSS e geração de quadros por DLSS: NVIDIA.
- Perfil Series X em 4K: imagem correta na referência, mas 7,4 fps e quase toda a VRAM de 8 GB.
- Mais threads de pouso, mais threads de lista, mais threads largas, envio separado: sem ganho ou pior.
- Write watch agressivo em blocos grandes: reduziu o envio, mas quebrou imagem, luz, reflexos, sombras e física.
- Janelas na placa, heap maior que o driver aceita, curva de cor quantizada e conteúdo das tabelas de cor como causa dos degraus.

## O que não entra

Executáveis, pacotes, dumps, arquivos do título, logs brutos, hashes longos, chaves, tokens e caminhos pessoais.

Fonte: documentos locais do fork Irmandade (`README.md`, `NOTES.md`, `PENDENCIAS-8GB.md`, `ROADMAP-8GB.md` e launcher 8 GB) e do pacote de 28/11, lidos sem executar binários.
