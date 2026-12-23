[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$V51,
 [Parameter(Mandatory=$true)][string]$V42,
 [Parameter(Mandatory=$true)][string]$Work,
 [string]$Python='python'
)
$ErrorActionPreference='Stop'
$Source=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../v53/e1')).Path
if(Test-Path -LiteralPath $Work){throw 'Use a fresh destination'}
$Results=Join-Path $Work 'results'
$Data=Join-Path $Results 'data'
$Runtime=Join-Path $Work 'runtime'
$Models=Join-Path $Work 'weights'
$Fits=Join-Path $Results 'fit'
New-Item -ItemType Directory -Path $Work | Out-Null
$env:PYTHONHASHSEED='42'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
function Invoke-E1Stage([string]$Stage,[string[]]$Parameters){
  & $Python -u (Join-Path $Source "$Stage.py") @Parameters | Tee-Object -FilePath (Join-Path $Work "$Stage.log")
  if($LASTEXITCODE -ne 0){throw "Failed $Stage"}
}
Invoke-E1Stage 'prepare' @($V51,$V42,$Runtime,$Data)
Invoke-E1Stage 'dataset' @($Runtime,$Data)
Invoke-E1Stage 'fit' @($Data,$Fits,$Models)
Invoke-E1Stage 'analysis' @($Results)
Invoke-E1Stage 'verify' @($Results,$Models)
Invoke-E1Stage 'review' @($Results)
Invoke-E1Stage 'figures' @($Results)
Invoke-E1Stage 'compare' @($PSScriptRoot,$Results)
