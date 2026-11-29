# Relatório de hardware: RX 7600 (8 GB) — levantamento

Levantamento inicial, sem medição própria. Nenhum comando foi executado nesta máquina e nenhum FPS aqui é atribuído à RX 7600. O que existe são referências externas de outros forks e de outras placas, consolidadas em [melhorias aplicáveis](../../docs/RX7600-MELHORIAS.md).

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
- **Resultado observado:** sem evidência própria; somente relatos externos listados abaixo.
- **Duração e código de erro:** não se aplica.

## Referências externas (não são desta máquina)

| Fonte | Placa | O que relata | Como usar aqui |
|---|---|---|---|
| Fork Irmandade | RX 7900 XTX, 64 GB | 40–46 GB de memória privada; 6–10 fps em rua com muitos carros e pessoas | Mostra o limite de RAM e da thread única; não é RX 7600 |
| Fork Irmandade | RX 9060 XT, 16 GB | 0,2–2 GB de RAM livre; Series S fecha com divisão por zero ao recusar a DLL do upscaler; driver AMD falha em certos pipelines; vidros listrados | Aviso para os primeiros testes nesta RX 7600 |
| Fork Irmandade | Ryzen 5 5500 | Mesmo processador desta máquina, mas com outra placa | Útil para comparar comportamento de CPU |
| Pacote de 28/11 | RTX 3070 Ti, 8 GB | 12,2–18,6 fps com DLSS Quality, mediana 15 | Não se aplica: DLSS é exclusivo de NVIDIA |

## Melhorias candidatas

Resumo em [melhorias aplicáveis](../../docs/RX7600-MELHORIAS.md). As que não dependem de DLSS e parecem mais pertinentes com 16 GB de RAM:

- espera curta por pipeline (24 ms) e criação antecipada dos pipelines;
- orçamento de texturas e memória residente menores;
- janelas de memória de 1 MiB e cópia de páginas comparadas antes do envio;
- sincronização do heap adiantada;
- filtro do tom magenta e chave da água para AMD;
- modo Series X em 1080p como alternativa ao Series S, se couber em 8 GB e 16 GB.

Nada disso é resultado medido na RX 7600. A ordem de teste e as variáveis que não devem ser repetidas estão no documento de melhorias.

## Como transformar isto em medição

    d3d12-capabilities.exe > minha-placa.txt
    gambiarra-cli.exe translate --list "<seu dump>\shaders.rpf" > minha-traducao.txt

Depois, uma sessão com os logs do projeto, uma variável por sessão, medindo por faixa de desenhos por quadro e anotando a RAM livre. Só então um preset em `configs/presets/` com `[measured]` apontando para este relatório.

## Evidência sanitizada

Sem logs brutos, capturas, executáveis, arquivos do título, chaves, tokens ou caminhos pessoais. Nenhum hash longo. Todos os números citados vêm de resumos públicos e estão marcados como externos.
