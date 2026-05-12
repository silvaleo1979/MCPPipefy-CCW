# =============================================================
#  Instalador do Pipefy MCP — versão executável
#  NÃO requer Python, Node.js ou nenhuma dependência.
#  Apenas distribua pipefy-mcp.exe + este script.
# =============================================================
#  O que este script faz:
#   1. Solicita o token da API do Pipefy
#   2. Copia pipefy-mcp.exe para C:\MCP\pipefy_mcp\
#   3. Atualiza o claude_desktop_config.json
# =============================================================

param(
    [string]$Token = "",
    [string]$ExePath = ""   # caminho do .exe (opcional, detectado automaticamente)
)

$ErrorActionPreference = "Stop"
$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Instalador Pipefy MCP (executável)" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# -- 1. Localizar o executável ----------------------------------
if ($ExePath -eq "") {
    $candidates = @(
        (Join-Path $SCRIPT_DIR "dist\pipefy-mcp.exe"),
        (Join-Path $SCRIPT_DIR "pipefy-mcp.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $ExePath = $c; break }
    }
}

if ($ExePath -eq "" -or -not (Test-Path $ExePath)) {
    Write-Host "✗ Executável pipefy-mcp.exe não encontrado." -ForegroundColor Red
    Write-Host "  Execute build.ps1 primeiro para gerar o executável," -ForegroundColor DarkGray
    Write-Host "  ou informe o caminho: .\instalar_exe.ps1 -ExePath C:\caminho\pipefy-mcp.exe" -ForegroundColor DarkGray
    exit 1
}

$sizeMB = [math]::Round((Get-Item $ExePath).Length / 1MB, 1)
Write-Host "[1/3] Executável encontrado: $ExePath ($sizeMB MB)" -ForegroundColor Green

# -- 2. Token Pipefy --------------------------------------------
Write-Host ""
if ($Token -eq "") {
    Write-Host "Cole seu token da API do Pipefy e pressione ENTER." -ForegroundColor Yellow
    Write-Host "(Pipefy → Perfil → Token de API)" -ForegroundColor DarkGray
    Write-Host ""
    $Token = Read-Host "Token Pipefy"
}

if ($Token -eq "") {
    Write-Host "✗ Token não informado. Instalação cancelada." -ForegroundColor Red
    exit 1
}
Write-Host "  -> Token recebido." -ForegroundColor DarkGray

# -- 3. Copiar executável para pasta de instalação --------------
Write-Host ""
Write-Host "[2/3] Instalando executável..." -ForegroundColor White

$INSTALL_DIR = "C:\MCP\pipefy_mcp"
if (-not (Test-Path $INSTALL_DIR)) {
    New-Item -ItemType Directory -Path $INSTALL_DIR -Force | Out-Null
}

$destExe = Join-Path $INSTALL_DIR "pipefy-mcp.exe"
Copy-Item -Path $ExePath -Destination $destExe -Force
Write-Host "  -> Copiado para: $destExe" -ForegroundColor Green

# -- 4. Atualizar claude_desktop_config.json --------------------
Write-Host ""
Write-Host "[3/3] Atualizando configuração do Claude Desktop..." -ForegroundColor White

$CONFIG_PATH = "$env:APPDATA\Claude\claude_desktop_config.json"

if (-not (Test-Path $CONFIG_PATH)) {
    $dir = Split-Path $CONFIG_PATH
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Set-Content -Path $CONFIG_PATH -Value '{"mcpServers":{}}' -Encoding UTF8
    Write-Host "  -> Arquivo de configuração criado." -ForegroundColor DarkGray
}

$config = Get-Content -Path $CONFIG_PATH -Raw -Encoding UTF8 | ConvertFrom-Json

if (-not $config.PSObject.Properties["mcpServers"]) {
    $config | Add-Member -MemberType NoteProperty -Name "mcpServers" -Value ([PSCustomObject]@{})
}

$entry = [PSCustomObject]@{
    command = $destExe
    args    = @()
    env     = [PSCustomObject]@{
        PIPEFY_TOKEN = $Token
    }
}

if ($config.mcpServers.PSObject.Properties["pipefy_rw"]) {
    $config.mcpServers.PSObject.Properties.Remove("pipefy_rw")
    Write-Host "  -> Entrada anterior 'pipefy_rw' substituída." -ForegroundColor DarkGray
}
$config.mcpServers | Add-Member -MemberType NoteProperty -Name "pipefy_rw" -Value $entry

$config | ConvertTo-Json -Depth 10 | Set-Content -Path $CONFIG_PATH -Encoding UTF8
Write-Host "  -> claude_desktop_config.json atualizado!" -ForegroundColor Green

# -- Resumo -----------------------------------------------------
Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Instalação concluída com sucesso!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Executável : $destExe" -ForegroundColor White
Write-Host "  Config     : $CONFIG_PATH" -ForegroundColor White
Write-Host ""
Write-Host "  PRÓXIMO PASSO: Feche e reabra o Claude Desktop." -ForegroundColor Yellow
Write-Host ""
