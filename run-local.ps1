# GramPool on localhost (Windows PowerShell): same as  py -3.12 run.py  (see RUNNING.md)
# If scripts are blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($v in @("3.12", "3.13", "3.14", "3.11")) {
        & py "-$v" -c "import sys" 2>$null
        if ($LASTEXITCODE -eq 0) { & py "-$v" run.py @args; exit $LASTEXITCODE }
    }
}
python run.py @args
exit $LASTEXITCODE
