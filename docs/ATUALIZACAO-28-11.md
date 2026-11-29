# Atualização 28/11 — pacote ajustado para 8 GB

Consolidação do que foi trazido para o repositório. A medição é de um launcher de terceiros (`vibeflow-port`, 28/11/2026), com um fork da via NVIDIA — não do GambiarraLauncher. Serve como referência externa: mostra que a classe Turing+ atende ao título, mas não vira preset nem FPS do runtime daqui.

Nenhum executável, dump, log bruto ou caminho pessoal entrou no repositório.

## Minha máquina

| Campo | Valor |
|---|---|
| GPU | AMD Radeon RX 7600, 8 GB (RDNA3) |
| CPU | Ryzen 5 5500 |
| RAM | 16 GB |
| Capacidades consultadas | Ainda não. Sem `d3d12-capabilities.exe`. |
| Medição própria | Ainda não. Sem FPS e sem relatório. |

- A referência da RTX 3070 Ti é de outro executável e de outra placa: não é medição desta máquina.
- DLSS é exclusivo de NVIDIA: nesta placa o perfil aplicável da fonte é o `s` (Series S sem DLSS), que a fonte diz não ter testado em AMD.
- O pacote traz DLLs FidelityFX, mas a fonte não mediu FSR nesta placa.
- 16 GB de RAM estão abaixo dos 18–23 GB que a fonte diz que o jogo usa: fechar navegador e Discord, e esperar travadas se a memória acabar.
- Nenhum número de FPS desta seção deve ser atribuído à RX 7600.

## Arquivos desta atualização

| Arquivo | O que tem |
|---|---|
| `README.md` | Matriz atualizada: Turing+ passa a ter referência externa de RTX 3070 Ti |
| `docs/hardware-compatibility.md` | Linha nova na matriz e explicação de como ler a referência externa |
| `docs/ESTADO-E-CONTINUACAO.md` | Referência ao pacote e novos documentos relacionados |
| `reports/hardware/rtx3070ti-2026-11-28.md` | Relatório completo, no estilo do README |
| `reports/hardware/estudo-via-nvidia.html` | Seção 5 nova, com o mesmo conteúdo no estudo da via NVIDIA |

## O que é o pacote

- Fork da via NVIDIA com DLSS, comando `play`, menu F1 e painel F3.
- Não traz o título: aponta para o dump do usuário, com `game_scarlett_master.exe`.
- Executável de terceiros, sem código-fonte completo; acompanha só o patch que escolhe a placa dedicada.
- Binário não assinado. **Não está no repositório.**

## O que mudou em 28/11

| Mudança | Efeito declarado |
|---|---|
| `PORT_CONSTANTS=1` ligado | Fim da cópia de 185 MB por quadro; 12–16 ms menos de preparo e ~3 fps em cena pesada |
| Perfil `sdb` | Series S + DLSS Balanced |
| Executável | O mesmo; quem preparou os shaders não precisa repetir |

## Como usar, segundo a fonte

1. Escrever o caminho do dump em `pasta-do-jogo.txt`, ou copiar o pacote para dentro da pasta do jogo.
2. Com o jogo fechado, rodar o preparo de shaders uma vez: traduz 25.760 shaders e compila os pipelines. ~40 min num i9-10900K; interrompido, continua depois.
3. Rodar o launcher. Na primeira vez baixa o DLSS da NVIDIA (~70 MB).
4. Fechar navegador e Discord: o jogo usa 18–23 GB de RAM.

## Perfis

| Perfil | O que é | Para quem |
|---|---|---|
| `sd` (padrão) | Series S + DLSS Quality | O mais estável em 8 GB |
| `sdb` | Series S + DLSS Balanced | Alivia a placa |
| `x` | Series X, 1080p para 1440p, DLSS Quality | Enche a VRAM de 8 GB |
| `s` | Series S sem DLSS | AMD/Intel; não testado em AMD |

F1 abre os ajustes. F3 abre as estatísticas.

## Ajustes medidos

| Ajuste | Valor | Sem ele | Equivalente aqui |
|---|---|---|---|
| Espera por shaders | 24 ms (padrão: 500) | Jogo preso em 3 fps enquanto compila | Preparo antes de jogar |
| Fila de texturas | 93 % da VRAM (padrão: 80 %) | Objetos pretos ou verdes; 15–21 mil texturas esperando | Residência; medir antes de portar |
| Luz indireta | 1 (padrão: 0,8) | Sombra muito escura | `ambient` |
| Constantes no heap da placa | `PORT_CONSTANTS=1` | 185 MB copiados por quadro | Exige mudança no runtime |

## O que medimos

RTX 3070 Ti 8 GB, i9-10900K, 32 GB, Windows 11, driver 621.40. Perfil `sd`, 30 minutos, medianas do log do próprio fork.

| Desenhos por quadro | fps | Preparo |
|---|---|---|
| 2–4 mil | 18,6 | 29 ms |
| 4–6 mil | 15,6 | 32 ms |
| 6–8 mil | 14,3 | 34 ms |
| 8–10 mil | 12,2 | 49 ms |

Mediana de 15 fps, pico de 24, nenhuma amostra abaixo de 6, nenhuma queda da placa. A placa ficou em 100 % e limitou a maior parte das cenas. É uma máquina só: referência, não garantia.

- RTX 5090 com processador mais novo: 41 fps relatados no perfil `sd`, pacote anterior, sem log anexado.
- Perfil `sdb`: 5 minutos de medida, sem diferença clara nesta placa.

## Problemas conhecidos

- Áreas novas engasgam na primeira visita, mesmo com o preparo de shaders.
- Trocar driver ou executável exige rodar o preparo de novo.
- Objetos verdes ou sem textura no perfil `x`: VRAM de 8 GB cheia.
- Ray tracing desligado: ligado, a imagem vira blocos e o fps cai pela metade.
- Geração de quadros por DLSS só em RTX 40 ou mais novas; o launcher deixa desligada.
- O jogo pode não fechar pelo X da janela; encerrar o processo pelo Gerenciador de Tarefas.
- Travadas longas depois de alguns minutos indicam RAM acabando.
- O autor do executável relatou uma sessão com `DXGI_ERROR_DEVICE_REMOVED`; build experimental.

## O que isso significa para o projeto

- Não vira preset: preset exige capacidades consultadas e logs do GambiarraLauncher.
- Confirma que Turing+ atende ao título e reforça o preparo de shaders e a junção de execuções indiretas como prioridades.
- Para virar resultado nosso faltam os dois comandos de sempre e uma sessão com nossos logs:

    d3d12-capabilities.exe > minha-placa.txt
    gambiarra-cli.exe translate --list "<seu dump>\shaders.rpf" > minha-traducao.txt

## O que não entra

- Executáveis e binários de terceiros.
- Dumps, arquivos, texturas e áudio do título.
- Logs brutos, chaves, tokens e caminhos pessoais.

Fonte: README do pacote `vibeflow-port` (28/11/2026), lido localmente sem executar o binário. Ver [relatório de hardware](../reports/hardware/rtx3070ti-2026-11-28.md) e [Via NVIDIA](../reports/hardware/estudo-via-nvidia.html#atualizacao-28-11).
