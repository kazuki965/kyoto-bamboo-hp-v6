[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PickerArgs
)

$ErrorActionPreference = 'Stop'

$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCommand) {
    $pythonPath = $pythonCommand.Source
} else {
    $pythonPath = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
}

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Python was not found. Run this integration from Codex or install Python 3.'
}

$pickerPath = Join-Path $PSScriptRoot 'unsplash_picker.py'
& $pythonPath $pickerPath @PickerArgs
exit $LASTEXITCODE
