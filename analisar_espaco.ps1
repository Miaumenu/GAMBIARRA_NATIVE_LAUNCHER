<#
Analisa possíveis itens para liberar espaço no Windows.
Somente leitura: não remove, move nem altera arquivos.
Gera relatorio_espaco.txt na Área de Trabalho.
#>

$ErrorActionPreference = 'SilentlyContinue'
$report = [System.Collections.Generic.List[string]]::new()
$report.Add("RELATORIO DE ESPACO - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$report.Add('MODO: somente leitura; nenhum arquivo será apagado.')
$report.Add('')

function Format-Size([long]$Bytes) {
    if ($Bytes -ge 1TB) { return ('{0:N2} TB' -f ($Bytes / 1TB)) }
    if ($Bytes -ge 1GB) { return ('{0:N2} GB' -f ($Bytes / 1GB)) }
    if ($Bytes -ge 1MB) { return ('{0:N0} MB' -f ($Bytes / 1MB)) }
    return ('{0:N0} KB' -f ($Bytes / 1KB))
}

function Get-TreeBytes([string]$Path) {
    $sum = [long]0
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return $sum }
    try {
        Get-ChildItem -LiteralPath $Path -File -Force -Recurse -ErrorAction SilentlyContinue |
            Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
            ForEach-Object { $sum += $_.Length }
    } catch { }
    return $sum
}

$report.Add('=== DISCO DO WINDOWS ===')
$drive = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"
if ($drive) {
    $report.Add("$($drive.DeviceID): $(Format-Size $drive.FreeSpace) livres de $(Format-Size $drive.Size)")
}
$report.Add('')

$report.Add('=== CACHES COMUNS (normalmente recriáveis; revisar antes de qualquer limpeza) ===')
$cachePaths = @(
    @{ Path = "$env:TEMP"; Label = 'Temporários do usuário' },
    @{ Path = "$env:LOCALAPPDATA\D3DSCache"; Label = 'Cache de shaders DirectX do usuário' },
    @{ Path = "$env:LOCALAPPDATA\NVIDIA\DXCache"; Label = 'Cache de shaders NVIDIA do usuário' },
    @{ Path = "$env:LOCALAPPDATA\NVIDIA\GLCache"; Label = 'Cache OpenGL NVIDIA do usuário' },
    @{ Path = "$env:LOCALAPPDATA\AMD\DxCache"; Label = 'Cache de shaders AMD do usuário' },
    @{ Path = "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\Cache"; Label = 'Cache do Chrome (não inclui perfil inteiro)' },
    @{ Path = "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\Cache"; Label = 'Cache do Edge (não inclui perfil inteiro)' },
    @{ Path = "$env:LOCALAPPDATA\Discord\Cache"; Label = 'Cache do Discord' },
    @{ Path = "$env:LOCALAPPDATA\npm-cache"; Label = 'Cache do npm' },
    @{ Path = "$env:LOCALAPPDATA\pip\Cache"; Label = 'Cache do pip' },
    @{ Path = "$env:USERPROFILE\.nuget\packages"; Label = 'Pacotes NuGet (podem ser necessários para builds offline)' },
    @{ Path = "$env:USERPROFILE\.gradle\caches"; Label = 'Cache Gradle (pode exigir novo download)' },
    @{ Path = "$env:USERPROFILE\.m2\repository"; Label = 'Cache Maven (pode exigir novo download)' },
    @{ Path = "$env:USERPROFILE\.cargo\registry\cache"; Label = 'Cache Cargo (pode exigir novo download)' }
)
foreach ($item in $cachePaths) {
    if (Test-Path -LiteralPath $item.Path -PathType Container) {
        $bytes = Get-TreeBytes $item.Path
        $report.Add(('[REVISAR] {0} — {1} — {2}' -f $item.Label, (Format-Size $bytes), $item.Path))
    }
}
$report.Add('')

$report.Add('=== ARQUIVOS DO WINDOWS (não apagar manualmente) ===')
$systemPaths = @(
    "$env:SystemRoot\SoftwareDistribution\Download",
    "$env:SystemRoot\WinSxS",
    "$env:SystemDrive\Windows.old"
)
foreach ($p in $systemPaths) {
    if (Test-Path -LiteralPath $p -PathType Container) {
        $report.Add("[SISTEMA] $(Format-Size (Get-TreeBytes $p)) — $p")
    }
}
try {
    $dism = & dism.exe /Online /Cleanup-Image /AnalyzeComponentStore 2>&1
    $report.Add('Análise do Component Store (DISM; informativa):')
    $dism | ForEach-Object { $report.Add("  $_") }
} catch { $report.Add('DISM não pôde ser executado nesta sessão.') }
$report.Add('Use Configurações > Sistema > Armazenamento > Arquivos temporários para avaliar limpeza do Windows.')
$report.Add('')

$report.Add('=== APLICATIVOS REGISTRADOS (tamanho informado pelo instalador; pode estar incompleto) ===')
$uninstallRoots = @(
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
$apps = foreach ($root in $uninstallRoots) {
    Get-ItemProperty $root | Where-Object { $_.DisplayName } | ForEach-Object {
        [pscustomobject]@{ Name=$_.DisplayName; Publisher=$_.Publisher; Size=[long]$_.EstimatedSize; Date=$_.InstallDate }
    }
}
$apps | Sort-Object Size -Descending | Select-Object -First 40 | ForEach-Object {
    $sizeText = if ($_.Size -gt 0) { Format-Size ($_.Size * 1KB) } else { 'tamanho não informado' }
    $report.Add("[REVISAR / desinstale em Configurações] $($_.Name) — $sizeText — $($_.Publisher)")
}
$report.Add('')

$report.Add('=== PASTAS GRANDES EM LOCAIS DE APLICATIVOS (somente leitura) ===')
$roots = @("$env:LOCALAPPDATA", "$env:ProgramData") | Where-Object { Test-Path -LiteralPath $_ }
foreach ($root in $roots) {
    $report.Add("Local: $root")
    Get-ChildItem -LiteralPath $root -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object {
        $bytes = Get-TreeBytes $_.FullName
        if ($bytes -ge 500MB) { $report.Add("[INVESTIGAR; não apagar direto] $(Format-Size $bytes) — $($_.FullName)") }
    }
}
$report.Add('')
$report.Add('=== OBSERVAÇÕES ===')
$report.Add('Este relatório não consegue determinar sozinho o que é “nosso” ou pessoal. Não examinei Desktop, Documentos, Downloads, projetos, jogos ou perfis inteiros.')
$report.Add('Itens marcados REVISAR são apenas pistas. Desinstale aplicativos pelo Windows e limpe caches pelo próprio aplicativo quando possível.')
$report.Add('Pastas de sistema, arquivos de paginação/hibernação e pastas de projetos não devem ser apagados manualmente.')

$outFile = Join-Path ([Environment]::GetFolderPath('Desktop')) 'relatorio_espaco.txt'
$report | Set-Content -LiteralPath $outFile -Encoding UTF8
Write-Host "Concluído. Relatório salvo em: $outFile" -ForegroundColor Green
Write-Host 'Nenhum arquivo foi apagado ou alterado.' -ForegroundColor Yellow
