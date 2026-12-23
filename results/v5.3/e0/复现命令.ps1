[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$V51,
 [Parameter(Mandatory=$true)][string]$V42,
 [Parameter(Mandatory=$true)][string]$Work,
 [string]$Python='python'
)
$ErrorActionPreference='Stop'
$Source=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../v53/e0')).Path
$Runtime=Join-Path $Work 'runtime'
$Out=Join-Path $Work 'results'
$Raw=Join-Path $Out 'raw'
if(Test-Path -LiteralPath $Work){throw 'Use a fresh destination'}
New-Item -ItemType Directory -Path $Out | Out-Null
$env:PYTHONHASHSEED='42'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
function Invoke-Stage([string]$Name,[string[]]$Parameters){
  & $Python -u (Join-Path $Source "$Name.py") @Parameters | Tee-Object -FilePath (Join-Path $Out "$Name.log")
  if($LASTEXITCODE -ne 0){throw "Failed $Name"}
}
Invoke-Stage 'setup_e0' @($V51,$V42,$Runtime,$Out)
Invoke-Stage 'record' @($Runtime,$Out,$Raw)
Invoke-Stage 'units' @($Out)
Invoke-Stage 'features' @($Out)
Invoke-Stage 'provenance' @($Runtime,$Out,$Raw)
Invoke-Stage 'labels' @($Runtime,$Out,$Raw)
Invoke-Stage 'verify' @($Out,$Raw)
Invoke-Stage 'compare' @($PSScriptRoot,$Out)
