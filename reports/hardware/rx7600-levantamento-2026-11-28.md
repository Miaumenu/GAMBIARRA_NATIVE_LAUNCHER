# Relatório de hardware: RX 7600 (8 GB) — levantamento

Levantamento inicial da máquina do autor: RX 7600 de 8 GB, Ryzen 5 5500 e 16 GB de RAM. Sem medição própria: nenhum comando foi executado aqui e nenhum FPS é atribuído a esta placa. Os números citados vêm de sessões publicadas do fork Irmandade, em hardware diferente, e não são resultado desta RX 7600.

## Ficha

| Campo | Valor |
|---|---|
| Data | 28/11/2026 |
| Commit ou versão | Não se aplica: nenhum binário deste projeto foi rodado nesta máquina |
| GPU e VRAM | AMD Radeon RX 7600, 8 GB |
| ID do adaptador, se disponível | Não consultado |
| Arquitetura informada pelo fabricante | RDNA3 (não consultada aqui) |
| Driver | Não informado |
| Windows | Não informado |
| CPU e RAM | Ryzen 5 5500 (6 núcleos, 12 threads), 16 GB |
| Shader Model consultado | Não consultado |
| MeshShaderTier consultado | Não consultado |
| WaveLaneCountMin/Max | Não consultado |
| RaytracingTier, se relevante | Não consultado |

## Procedimento

- **Comando:** nenhum. Faltam `d3d12-capabilities.exe` e `gambiarra-cli.exe translate --list`.
- **Etapa alcançada:** não determinada neste runtime.
- **Resultado esperado:** registrar capacidades, estágio e uma sessão com logs do projeto antes de propor preset.
- **Resultado observado:** sem evidência própria; somente sessões externas do fork, em hardware diferente.
- **Duração e código de erro:** não se aplica.

## Limite conhecido para esta máquina

- O título pede de 21 a 23 GB de memória; com 16 GB o sistema pagina.
- Abaixo de 3 GB livres, há relato de 4–9 fps em qualquer cena.
- Sessões externas com o mesmo processador relataram entre 0,2 e 2 GB de memória livre.
- Sessões publicadas do fork em RDNA3 com mais memória chegaram a 40–46 GB de memória privada e ainda assim ficaram entre 6 e 10 fps em cenas pesadas.

## Melhorias candidatas

Resumo em [melhorias aplicáveis](../../docs/RX7600-MELHORIAS.md). As que não dependem de upscaling e parecem mais pertinentes com 16 GB de RAM:

- espera curta por pipeline (24 ms) e criação antecipada dos pipelines;
- orçamento de texturas e memória residente menores;
- janelas de memória de 1 MiB e comparação de páginas antes do envio;
- sincronização do heap adiantada;
- filtro do tom magenta e chave da água para AMD;
- modo Series X em 1080p como alternativa ao Series S, se couber em 8 GB e 16 GB.

Nada disso é resultado medido nesta RX 7600. A ordem de teste e o que não deve ser repetido estão no documento de melhorias.

## Como transformar isto em medição

    d3d12-capabilities.exe > minha-placa.txt
    gambiarra-cli.exe translate --list "<seu dump>\shaders.rpf" > minha-traducao.txt

Depois, uma sessão com os logs do projeto, uma variável por sessão, medindo por faixa de desenhos por quadro e anotando a RAM livre. Só então um preset em `configs/presets/` com `[measured]` apontando para este relatório.

## Evidência sanitizada

Sem logs brutos, capturas, executáveis, arquivos do título, chaves, tokens, caminhos pessoais ou hashes longos. Nenhum número de outra placa é apresentado como resultado desta máquina.
