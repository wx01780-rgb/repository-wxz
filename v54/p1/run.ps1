param(
    [string]$Python='python',
    [string]$Parts,
    [switch]$Reproduce,
    [string]$Work,
    [string]$V51,
    [string]$V42,
    [switch]$PrepareOnly
)
$ErrorActionPreference='Stop'
$env:PYTHONHASHSEED='42'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$ref=(Resolve-Path "$PSScriptRoot/../../results/v5.4/p1").Path
if(!$Reproduce -and !$PrepareOnly){
    $inputs=@($ref)
    if($Parts){$inputs+=$Parts}
    & $Python "$PSScriptRoot/verify.py" @inputs
    if ($LASTEXITCODE){throw 'Verification failed'}
    return
}
if(!$V51 -or !$V42 -or !$Work -or (Test-Path -LiteralPath $Work)){throw 'Provide V51, V42 and a fresh Work directory'}
$W=(New-Item -ItemType Directory -Path $Work).FullName
$O=Join-Path $W 'results'
function Invoke-P1Script([string]$Name,[string[]]$Arguments,[string]$LogName){
    & $Python (Join-Path $PSScriptRoot $Name) @Arguments | Tee-Object -FilePath "$W/$LogName.log"
    if($LASTEXITCODE){throw "Failure in $LogName"}
}
Invoke-P1Script 'prepare.py' @($W,$O,$V51,$V42) 'prepare'
if((Get-FileHash "$O/prelock.json").Hash -ne (Get-FileHash "$ref/prelock.json").Hash){throw 'Protocol mismatch'}
Invoke-P1Script 'tests.py' @($W,$O) 'tests'
if($PrepareOnly){Write-Output 'Locked inputs and synthetic tests verified. No full trajectories.';return}
foreach($stage in 'pilot','remaining'){Invoke-P1Script 'execute.py' @($W,$O,$stage) $stage}
Invoke-P1Script 'analysis.py' @($W,$O) 'analysis'
Invoke-P1Script 'traces.py' @('pack',$W,$O,"$W/parts") 'trace'
Invoke-P1Script 'verify.py' @($O,"$W/parts") 'verify'
foreach($k in 'jobs/S0','jobs/S1','jobs/S2','jobs/S3','summary','type_summary','paired','intervals','screening','contrasts'){
    if((Get-FileHash "$O/$k.csv").Hash -ne (Get-FileHash "$ref/$k.csv").Hash){throw "Difference in $k"}
}
Write-Output "Scientific results match $O"
