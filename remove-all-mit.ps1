# Script para remover todas as referências a licença MIT
$targetPath = "C:\Users\X\Desktop\MEU PROPIO LAUNCHER\BRS-Launcher-GTA6-Port\inspiration"

Write-Host "`n========================================"
Write-Host "  REMOVENDO TODAS AS LICENÇAS MIT"
Write-Host "========================================`n"

$licenseDeleted = 0
$mdCleaned = 0
$codeCleaned = 0
$jsonCleaned = 0

# 1. REMOVER ARQUIVOS LICENSE
Write-Host "1. Removendo arquivos LICENSE..."
Get-ChildItem $targetPath -Recurse -Filter "LICENSE*" -File | ForEach-Object {
    Remove-Item $_.FullName -Force
    $licenseDeleted++
    Write-Host "   Removido: $($_.Name)"
}

# 2. LIMPAR MARKDOWN
Write-Host "`n2. Limpando arquivos .md..."
Get-ChildItem $targetPath -Recurse -Filter "*.md" -File | ForEach-Object {
    $content = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
    if ($content -match "\bMIT\b") {
        $newContent = $content -replace 'MIT License', '' `
                                       -replace 'MIT license', '' `
                                       -replace '\bMIT\b', '' `
                                       -replace '\[MIT\]\([^\)]+\)', '' `
                                       -replace '`MIT`', '' `
                                       -replace '\(MIT\)', ''
        
        if ($content -ne $newContent) {
            Set-Content -Path $_.FullName -Value $newContent -NoNewline
            $mdCleaned++
            Write-Host "   Limpo: $($_.Name)"
        }
    }
}

# 3. LIMPAR CÓDIGO
Write-Host "`n3. Limpando arquivos de código..."
Get-ChildItem $targetPath -Recurse -Include "*.js","*.ts","*.jsx","*.tsx" -File | ForEach-Object {
    $content = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
    if ($content -match "\bMIT\b") {
        $newContent = $content -replace '/\*.*?MIT.*?\*/', '' `
                                       -replace '//.*MIT.*', ''
        
        if ($content -ne $newContent) {
            Set-Content -Path $_.FullName -Value $newContent -NoNewline
            $codeCleaned++
            Write-Host "   Limpo: $($_.Name)"
        }
    }
}

# 4. LIMPAR package.json
Write-Host "`n4. Limpando package.json..."
Get-ChildItem $targetPath -Recurse -Filter "package.json" -File | ForEach-Object {
    $content = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
    if ($content -match '"license"\s*:\s*"MIT"') {
        $newContent = $content -replace '"license"\s*:\s*"MIT"', '"license": "UNLICENSED"'
        Set-Content -Path $_.FullName -Value $newContent -NoNewline
        $jsonCleaned++
        Write-Host "   Limpo: package.json"
    }
}

# RESUMO
Write-Host "`n========================================"
Write-Host "  RESUMO"
Write-Host "========================================"
Write-Host "Arquivos LICENSE removidos: $licenseDeleted"
Write-Host "Arquivos .md limpos: $mdCleaned"
Write-Host "Arquivos código limpos: $codeCleaned"
Write-Host "Arquivos package.json limpos: $jsonCleaned"
Write-Host "========================================`n"
