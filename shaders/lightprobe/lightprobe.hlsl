// lightprobe.hlsl — diagnóstico de luz do GambiarraLauncher (fator de lux / exposição)
//
// Compute shader de diagnóstico, não-intrusivo: copia por quadro as entradas e
// saídas dos programas de luz do título (PS_CalculateExposure e
// ComputeLuxCompressionInfo) para um anel (ring) na GPU, que o processador lê
// alguns quadros depois (uma linha por quadro em CSV). Prova que a cutscene
// preta vem do fator de compressão de lux = 0. Ver
// reports/hardware/estudo-academico-cutscene-preta-fator-lux-2026-11-28.md
//
// Porte de crates/victory-gpu/src/lightprobe.rs do fork VIctory-Belobug-AMD-a-publier
// (GPL-3.0). Este projeto é GPL-3.0; mantido o crédito de origem.
//
// Dois entry points, selecionados por #define (um por invocação):
//   EXPOSURE -> entry "exposure"  (lê PS_CalculateExposure)
//   LUX      -> entry "lux"       (lê/força ComputeLuxCompressionInfo)
//
// Perfil: cs_5_1. A assinatura raiz vem embutida (macro RS), passada na linha de
// comando. Ver README.md nesta pasta para os comandos fxc exatos.

cbuffer Set : register(b0) { uint record; uint force_on; float force_value; uint unused2; };
RWByteAddressBuffer ring : register(u0);

#ifdef EXPOSURE
Texture2D<float4> average : register(t0);   // luminância média (alvo 1x1)
Texture2D<float4> before  : register(t1);   // exposição do quadro anterior (1x1)
[RootSignature(RS)]
[numthreads(1, 1, 1)]
void exposure() {
    uint at = record * 256;
    ring.Store4(at,      asuint(average.Load(int3(0, 0, 0))));
    ring.Store4(at + 16, asuint(before.Load(int3(0, 0, 0))));
    ring.Store(at + 252, record + 1);
}
#endif

#ifdef LUX
Texture2D<float4> input  : register(t0);    // faixa de luminância da cena (entrada do lux)
RWByteAddressBuffer output : register(u3);   // saída do lux: (fator, 1/fator, ...)
[RootSignature(RS)]
[numthreads(1, 1, 1)]
void lux() {
    uint at = record * 256;
    ring.Store4(at + 32, output.Load4(0));                      // o fator que o título calculou
    ring.Store4(at + 48, asuint(input.Load(int3(0, 0, 0))));   // a entrada (sã mesmo na tela preta)
    // Força (GAMBIARRA_FORCE_LUX): sobrescreve o fator de lux, que foi medido em
    // 0 (escala toda a iluminação para preto). A saída é (fator, 1/fator, ...).
    // 0 -> preto; 1.0 -> branco (superexposto). Diagnóstico, não cura: o fator
    // correto é calculado por quadro pelo título.
    if (force_on != 0) {
        float v = force_value;
        output.Store4(0, asuint(float4(v, 1.0 / v, v, 1.0 / v)));
    }
}
#endif
