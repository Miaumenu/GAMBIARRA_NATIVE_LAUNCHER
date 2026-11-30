# lightprobe — shader de diagnóstico de luz (fator de lux / exposição)

Compute shader **não-intrusivo** que mede, quadro a quadro, o que os programas de
luz do título fazem, para diagnosticar a **cutscene preta**. Ele só *lê* os
buffers que o título já produz e os copia para um anel na GPU; a imagem não muda
por causa da medição (exceto o modo de força opcional, abaixo).

Prova, com este shader, que a tela preta vem do **fator de compressão de lux = 0**
emitido por `ComputeLuxCompressionInfo` (entradas sãs, saída 0 → multiplica toda a
luz por zero). Estudo completo:
[`reports/hardware/estudo-academico-cutscene-preta-fator-lux-2026-11-28.md`](../../reports/hardware/estudo-academico-cutscene-preta-fator-lux-2026-11-28.md).

## Arquivos

| Arquivo | O que é |
|---|---|
| `lightprobe.hlsl` | fonte (dois entry points, selecionados por `#define`) |
| `lightprobe_exposure.cso` | binário compilado do entry `exposure` (cs_5_1) |
| `lightprobe_lux.cso` | binário compilado do entry `lux` (cs_5_1) |

## Entry points

- **`exposure`** (`#define EXPOSURE`): lê `PS_CalculateExposure` — luminância média
  (1×1) e a exposição do quadro anterior.
- **`lux`** (`#define LUX`): lê `ComputeLuxCompressionInfo` — a saída (o fator) e a
  entrada (faixa de luminância). Com `force_on != 0`, **sobrescreve** o fator por
  `force_value` (diagnóstico: `0`→preto, `1.0`→branco).

## Assinaturas raiz (embutidas via macro `RS`)

```
exposure: RootConstants(num32BitConstants=4, b0), DescriptorTable(SRV(t0)), DescriptorTable(SRV(t1)), UAV(u0)
lux:      RootConstants(num32BitConstants=4, b0), DescriptorTable(SRV(t0)), DescriptorTable(UAV(u3)), UAV(u0)
```

## Compilar você mesmo (fxc, Windows SDK)

Crie um wrapper por entry (define o perfil + a assinatura) e inclua o `.hlsl`:

```hlsl
// wrap_lux.hlsl
#define LUX 1
#define RS "RootConstants(num32BitConstants=4, b0), DescriptorTable(SRV(t0)), DescriptorTable(UAV(u3)), UAV(u0)"
#include "lightprobe.hlsl"
```

```powershell
fxc /nologo /T cs_5_1 /E lux /O3 /I . /Fo lightprobe_lux.cso wrap_lux.hlsl
```

(Troque `LUX`/`lux`/`RS` por `EXPOSURE`/`exposure` para o outro entry.) No
GambiarraLauncher o próprio runtime compila o `.hlsl` com `cs_5_1` via `D3DCompile`
(ver `crates/gambiarra-gpu/src/lightprobe.rs`); os `.cso` aqui são para quem quer
inspecionar ou reusar o binário sem recompilar.

## Licença

GPL-3.0. Porte de `crates/victory-gpu/src/lightprobe.rs` do fork
`VIctory-Belobug-AMD-a-publier`. Mantido o crédito de origem.
