param(
 [Parameter(Mandatory)][string]$V51,
 [Parameter(Mandatory)][string]$Review42,
 [Parameter(Mandatory)][string]$Manual,
 [Parameter(Mandatory)][string]$M02,
 [Parameter(Mandatory)][string]$Work,
 [string]$Python='python'
)
$ErrorActionPreference='Stop'
$env:PYTHONHASHSEED='42'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
if(Test-Path -LiteralPath $Work){throw 'Select a new workspace outside the checkout.'}
$W=(New-Item -ItemType Directory -Path $Work).FullName
$O=Join-Path $W 'results'
$Reference=Join-Path $PSScriptRoot '../../results/v5.3/e11a'
function Invoke-DiagnosticPython([string]$File,[string[]]$Inputs,[string]$LogName){
    & $Python (Join-Path $PSScriptRoot $File) @Inputs | Tee-Object -FilePath (Join-Path $W "$LogName.log")
    if ($LASTEXITCODE -ne 0){throw "Failed $LogName"}
}
Invoke-DiagnosticPython 'prepare.py' @($W,$O,$V51,$Review42,$Manual,$M02) 'prepare'
if((Get-FileHash -LiteralPath "$O/lock.json").Hash -ne (Get-FileHash -LiteralPath "$Reference/lock.json").Hash){throw 'Lock mismatch'}
foreach($phase in 'pilot','remaining'){
    Invoke-DiagnosticPython 'replay.py' @($W,$O,$phase) $phase
}
foreach($phase in 'mechanism','summarize','observe','evidence'){
    Invoke-DiagnosticPython "$phase.py" @($W,$O) $phase
}
Invoke-DiagnosticPython 'pack_records.py' @($W,$O,"$W/parts") 'pack'
Invoke-DiagnosticPython 'verify.py' @($O,"$W/parts") 'verify'
foreach($name in 'A1_resource','A2_dag','A3_deadline','A4_chain','A5_observability','blocker_paths','event_trace_index','visibility_states','cases','case_jobs','case_nodes','case_arcs'){
    if((Get-FileHash -LiteralPath "$O/$name.csv").Hash -ne (Get-FileHash -LiteralPath "$Reference/$name.csv").Hash){throw "Scientific result mismatch $name"}
}
Write-Output "PASS $O"
