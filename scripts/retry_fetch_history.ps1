# Keeps retrying fetch_history.py until overtakesPerRace has no nulls left
# (i.e. 2024, 2025 and 2026 are all filled in), waiting out FastF1's hourly
# rate limit between attempts. Safe to re-run or Ctrl-C at any time -- each
# attempt resumes from whatever is already cached, and history.json is only
# ever overwritten with the newly-fetched data plus whatever was already
# there, never corrupted.

$maxAttempts = 12
$waitSeconds = 3900  # 65 min -- a bit more than FastF1's 1h window, to be safe

for ($i = 1; $i -le $maxAttempts; $i++) {
    Write-Host "=== Attempt $i of ${maxAttempts}: $(Get-Date -Format 'HH:mm:ss') ==="
    & .venv\Scripts\python.exe scripts\fetch_history.py

    $data = Get-Content data\history.json -Raw | ConvertFrom-Json
    $o = $data.overtakesPerRace
    $remaining = @('2024', '2025', '2026') | Where-Object { $null -eq $o.$_ }

    if ($remaining.Count -eq 0) {
        Write-Host "=== DONE: all years filled in. ==="
        break
    }

    Write-Host "=== Still missing: $($remaining -join ', '). Waiting $waitSeconds s for the rate limit to clear... ==="
    if ($i -lt $maxAttempts) {
        Start-Sleep -Seconds $waitSeconds
    } else {
        Write-Host "=== Hit max attempts ($maxAttempts). Stopping -- rerun this script manually later. ==="
    }
}
