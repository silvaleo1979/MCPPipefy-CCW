# =============================================================
#  Build -- Pipefy MCP Server -> executavel Windows (.exe)
#  Requer: Python 3.10+ instalado na maquina de build
#  Resultado: dist\pipefy-mcp.exe  (sem dependencias externas)
# =============================================================

param(
    [switch]$SkipVenv
)

$ErrorActionPreference = "Stop"
$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Build: Pipefy MCP -> pipefy-mcp.exe" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# -- 1. Verificar Python ----------------------------------------
$python = $null
foreach ($cmd in @("python", "python3", "py")) {
    try {
        $v = & $cmd --version 2>&1
        if ($LASTEXITCODE -eq 0) { $python = $cmd; break }
    } catch {}
}
if (-not $python) {
    Write-Host "x Python nao encontrado." -ForegroundColor Red
    Write-Host "  Instale em https://python.org e tente novamente." -ForegroundColor DarkGray
    exit 1
}
$pyVersion = (& $python --version 2>&1).ToString().Trim()
Write-Host "[1/5] Python encontrado: $pyVersion" -ForegroundColor Green

# -- 2. Criar venv de build (isolado) ---------------------------
$VENV_DIR = Join-Path $SCRIPT_DIR ".venv-build"

if (-not $SkipVenv) {
    Write-Host ""
    Write-Host "[2/5] Criando ambiente virtual de build..." -ForegroundColor White
    if (Test-Path $VENV_DIR) {
        Remove-Item -Recurse -Force $VENV_DIR | Out-Null
    }
    & $python -m venv $VENV_DIR | Out-Null
    Write-Host "  -> Ambiente criado em: $VENV_DIR" -ForegroundColor DarkGray
    $pip    = Join-Path $VENV_DIR "Scripts\pip.exe"
    $python = Join-Path $VENV_DIR "Scripts\python.exe"
} else {
    Write-Host ""
    Write-Host "[2/5] Usando Python do sistema (--SkipVenv)." -ForegroundColor DarkGray
    $pip = "pip"
}

# -- 3. Instalar dependencias + PyInstaller ---------------------
Write-Host ""
Write-Host "[3/5] Instalando dependencias..." -ForegroundColor White
& $pip install --quiet --upgrade pip
& $pip install --quiet "mcp[cli]" httpx "httpx[socks]" pyinstaller
Write-Host "  -> Dependencias instaladas." -ForegroundColor Green

# -- 4. Rodar PyInstaller ---------------------------------------
Write-Host ""
Write-Host "[4/5] Empacotando com PyInstaller..." -ForegroundColor White

$pyinstaller = if ($SkipVenv) { "pyinstaller" } else { Join-Path $VENV_DIR "Scripts\pyinstaller.exe" }
$serverPy    = Join-Path $SCRIPT_DIR "server.py"
$distDir     = Join-Path $SCRIPT_DIR "dist"
$buildDir    = Join-Path $SCRIPT_DIR "build"

& $pyinstaller `
    --onefile `
    --name pipefy-mcp `
    --distpath $distDir `
    --workpath $buildDir `
    --specpath $SCRIPT_DIR `
    --hidden-import "mcp.server.fastmcp" `
    --hidden-import "mcp.server.stdio" `
    --hidden-import "mcp.server" `
    --hidden-import "anyio._backends._asyncio" `
    --hidden-import "anyio._backends._trio" `
    --hidden-import "httpx" `
    --hidden-import "httpcore" `
    --hidden-import "starlette" `
    --hidden-import "uvicorn" `
    --collect-all mcp `
    --noconfirm `
    --clean `
    $serverPy 2>&1 | Where-Object { $_ -match "(ERROR|WARNING|Building|completed)" }

$exePath = Join-Path $distDir "pipefy-mcp.exe"
if (-not (Test-Path $exePath)) {
    Write-Host ""
    Write-Host "x Build falhou. Verifique os erros acima." -ForegroundColor Red
    exit 1
}

$sizeMB = [math]::Round((Get-Item $exePath).Length / 1MB, 1)
Write-Host "  -> Build concluido! ($sizeMB MB)" -ForegroundColor Green

# -- 5. Limpar artefatos temporarios ----------------------------
Write-Host ""
Write-Host "[5/5] Limpando artefatos temporarios..." -ForegroundColor White
if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir }
if (Test-Path $VENV_DIR) { Remove-Item -Recurse -Force $VENV_DIR }
$specFile = Join-Path $SCRIPT_DIR "pipefy-mcp.spec"
if (Test-Path $specFile) { Remove-Item -Force $specFile }
Write-Host "  -> Limpo." -ForegroundColor DarkGray

# -- Resumo -----------------------------------------------------
Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Executavel gerado com sucesso!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Arquivo : $exePath" -ForegroundColor White
Write-Host "  Tamanho : $sizeMB MB" -ForegroundColor White
Write-Host ""
Write-Host "  Proximo passo:" -ForegroundColor Yellow
Write-Host "  Execute instalar_exe.ps1 para configurar o Claude Desktop." -ForegroundColor Yellow
Write-Host "  Ou distribua o .exe para outros usuarios." -ForegroundColor Yellow
Write-Host ""
