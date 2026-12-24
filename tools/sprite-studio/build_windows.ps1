$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    } else {
        throw 'Instale Python 3.10 ou superior (64 bits) e execute novamente.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar ambiente virtual.' }
}
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $Python -m pip install -r requirements.txt 'pyinstaller>=6.11,<7'
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependencias.' }
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Os testes falharam; executavel nao gerado.' }
& $Python -m PyInstaller --noconfirm --clean --onefile --windowed --name SupertuxON-SpriteStudio sprite_studio.py
if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar executavel.' }
Write-Host "Executavel: $PSScriptRoot\dist\SupertuxON-SpriteStudio.exe"
