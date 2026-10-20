param([switch]$ListOnly)
$ErrorActionPreference = 'Stop'
$builder = Join-Path $PSScriptRoot 'build_submission.py'
if ($ListOnly) { python $builder --list-only } else { python $builder }
if ($LASTEXITCODE -ne 0) { throw 'Delivery packaging failed' }

