# Compatibilidade de hardware

Esta matriz separa medições deste checkout de relatos externos e de hipóteses. Uma geração de GPU indicada como alvo não é considerada compatível até ser testada com a versão e o driver anotados.

## Requisitos que o runtime consulta

O projeto usa D3D12 no host. A inicialização deve consultar o adaptador e o driver para obter o Shader Model, mesh shader tier, wave operations, ray tracing e suporte aos formatos realmente usados. O nome AMD, NVIDIA ou Intel não substitui essas consultas.

| Resultado | Significado |
|---|---|
| Compatível testado | O cenário definido foi concluído na combinação registrada de GPU, driver e sistema. |
| Parcial | Algumas fases funcionaram, mas há uma limitação reproduzida. |
| Bloqueado por capacidade | Uma capacidade obrigatória consultada não existe no adaptador. |
| Não testado | Não há resultado reproduzível para essa combinação. |

## Resultados conhecidos

| Adaptador | Capacidades observadas | Resultado | Evidência |
|---|---|---|---|
| Radeon RX 550, GCN 4, 2 GB | Mesh shader ausente; Shader Model 6.5; wave lanes 64/64 | Parcial: apresenta arte de carregamento, não inicia renderização do mundo | [Relatório RX 550](../reports/hardware/rx550-2026-11-27.md) |
| WARP | Adaptador de software; capacidades abaixo dos requisitos do mundo | Não é uma validação de GPU física nem de desempenho | [Relatório RX 550](../reports/hardware/rx550-2026-11-27.md) |
| Radeon RX 7900 XTX | Relato externo de execução; sem reprodução neste checkout | Não verificado pela equipe | Referenciado no histórico do README técnico |
| RTX 3070 Ti, 8 GB, driver 621.40 | Capacidades **não consultadas por este projeto**; classe Turing+ tem mesh shaders e Wave32 por arquitetura | Externo: fork da via NVIDIA roda o título em Series S + DLSS Quality, com mediana de 15 fps em sessão de 30 min; **não é medição do GambiarraLauncher** | [Relatório RTX 3070 Ti](../reports/hardware/rtx3070ti-2026-11-28.md) |
| RX 7600, 8 GB, Ryzen 5 5500, 16 GB | Não consultadas | Hardware do autor, **sem relatório nem medição**: não há FPS, estágio ou capacidade registrada | [Levantamento RX 7600](../reports/hardware/rx7600-levantamento-2026-11-28.md) · [Melhorias RX 7600](RX7600-MELHORIAS.md) |

### Como ler a linha externa da RTX 3070 Ti

Ela responde à pergunta "esta classe de placa chega ao mundo?": sim, num executável fork
da via NVIDIA, com preparo prévio de shaders e quatro ajustes medidos pelo autor do
pacote. Ela **não** responde "o GambiarraLauncher roda nela?": para isso faltam as duas
saídas que o projeto exige (`d3d12-capabilities.exe` e `gambiarra-cli.exe translate
--list`) e uma sessão com os nossos logs. Por isso não há preset nem FPS do runtime
nesta linha, e o campo de capacidades fica marcado como não consultado em vez de ser
inferido da arquitetura.

Os ajustes que a fonte externa credita — espera curta por shaders, fila de texturas
mais larga, luz indireta mais forte e leitura das constantes do jogo no heap da placa —
estão explicados com os números e as limitações no [relatório](../reports/hardware/rtx3070ti-2026-11-28.md)
e no [estudo da via NVIDIA](../reports/hardware/estudo-via-nvidia.html#atualizacao-28-11).
Só o primeiro e o terceiro têm equivalente direto no nosso caminho hoje; os outros dois
dependem de trabalho no runtime e devem ser medidos antes de virar preset.

## Antes de adicionar um resultado

1. Registre modelo e ID do adaptador, driver, Windows, commit e capacidades retornadas pela API.
2. Informe o comando, a etapa alcançada, o resultado esperado e o observado.
3. Anexe apenas trechos de log sanitizados; não anexe executáveis, arquivos do jogo, dumps ou caminhos pessoais.
4. Envie um relatório em `reports/hardware/` usando o modelo comum.

Consulte [Portabilidade de GPU](gpu-portability.md) e [Diagnóstico de falhas de GPU](debugging-gpu-hangs.md).
