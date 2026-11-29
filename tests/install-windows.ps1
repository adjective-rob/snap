$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\install.ps1')

function Assert-True([bool] $Condition, [string] $Message) {
    if (-not $Condition) { throw $Message }
}

$testDirectory = Join-Path $env:TEMP ("snap-install-test-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testDirectory | Out-Null
try {
    $configPath = Join-Path $testDirectory 'mcp.json'
    $original = @{
        editor = 'keep this setting'
        mcpServers = @{
            other = @{ command = 'other-tool'; args = @('--keep') }
        }
    } | ConvertTo-Json -Depth 10
    Set-Content -LiteralPath $configPath -Value $original -Encoding UTF8

    Merge-SnapServer $configPath
    $first = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    Assert-True ($first.editor -eq 'keep this setting') 'Unrelated top-level settings changed.'
    Assert-True ($first.mcpServers.other.command -eq 'other-tool') 'The existing MCP entry changed.'
    Assert-True ($first.mcpServers.snap.command -eq $venvPython) 'The Snap Python path is incorrect.'
    Assert-True ($first.mcpServers.snap.args[0] -eq $serverPath) 'The Snap server path is incorrect.'

    Merge-SnapServer $configPath
    $second = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    Assert-True (@($second.mcpServers.PSObject.Properties | Where-Object Name -eq 'snap').Count -eq 1) 'Rerunning duplicated the Snap entry.'
    Assert-True ($second.mcpServers.other.command -eq 'other-tool') 'Rerunning changed the existing MCP entry.'

    $malformedPath = Join-Path $testDirectory 'malformed.json'
    $malformed = '{ invalid json'
    Set-Content -LiteralPath $malformedPath -Value $malformed -NoNewline -Encoding UTF8
    $threw = $false
    try { Merge-SnapServer $malformedPath } catch { $threw = $true }
    Assert-True $threw 'Malformed JSON was not rejected.'
    Assert-True ((Get-Content -LiteralPath $malformedPath -Raw) -eq $malformed) 'Malformed JSON was overwritten.'

    $wrongTypePath = Join-Path $testDirectory 'wrong-type.json'
    $wrongType = '{"mcpServers":[]}'
    Set-Content -LiteralPath $wrongTypePath -Value $wrongType -NoNewline -Encoding UTF8
    $threw = $false
    try { Merge-SnapServer $wrongTypePath } catch { $threw = $true }
    Assert-True $threw 'An invalid mcpServers value was not rejected.'
    Assert-True ((Get-Content -LiteralPath $wrongTypePath -Raw) -eq $wrongType) 'An invalid mcpServers value was overwritten.'

    # ----- Rebuilding the virtual environment -----
    $python = Get-Command python -ErrorAction SilentlyContinue
    Assert-True ($null -ne $python) 'python is needed for the virtual environment checks.'
    $venv = Join-Path $testDirectory 'mcp server\.venv'
    $venvExe = Join-Path $venv 'Scripts\python.exe'
    $stale = Join-Path $venv 'stale-package'
    $build = { & $python.Source -m venv --without-pip $venv; if ($LASTEXITCODE -ne 0) { throw 'venv failed' } }

    Update-Venv $venv $build
    Assert-True (Test-Path -LiteralPath $venvExe) 'The first build did not create the environment.'
    Set-Content -LiteralPath $stale -Value 'left by an old dependency'

    # A failed build puts the old environment back.
    $threw = $false
    try { Update-Venv $venv { New-Item -ItemType Directory -Path $venv | Out-Null; throw 'no network' } } catch { $threw = $true }
    Assert-True $threw 'A failed build was not reported.'
    Assert-True (Test-Path -LiteralPath $stale) 'A failed build did not restore the old environment.'
    Assert-True (-not (Test-Path -LiteralPath "$venv.old")) 'A failed build left .venv.old behind.'

    # A running server: Windows locks its files, so nothing may be touched.
    $server = Start-Process -FilePath $venvExe -ArgumentList '-c', '"import time; time.sleep(120)"' -PassThru -WindowStyle Hidden
    try {
        Start-Sleep -Seconds 2
        Assert-True (-not $server.HasExited) 'The stand-in server did not start.'
        Assert-True ((Get-VenvProcess $venv).Count -ge 1) 'The running server was not detected.'
        $message = ''
        try { Update-Venv $venv $build } catch { $message = $_.Exception.Message }
        Assert-True ($message -match 'MCP server is running') "Rebuilding under a running server gave: '$message'"
        Assert-True (Test-Path -LiteralPath $stale) 'The environment changed under a running server.'
        Assert-True (-not (Test-Path -LiteralPath "$venv.old")) 'The environment was moved under a running server.'
        Assert-True (-not $server.HasExited) 'The running server was stopped.'

        # Even if the process is missed, Windows itself refuses the move.
        $moved = $true
        try { [System.IO.Directory]::Move($venv, "$venv.old") } catch { $moved = $false }
        if ($moved) { [System.IO.Directory]::Move("$venv.old", $venv) }
        Write-Host "Windows refuses to move an environment in use: $(-not $moved)"
    }
    finally {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
        $server.WaitForExit()
        # The interpreter the launcher started is a separate process.
        Get-CimInstance Win32_Process -Filter "ParentProcessId = $($server.Id)" -ErrorAction SilentlyContinue |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Seconds 1
    }

    # With the server closed the rebuild goes through and drops the stale file.
    Update-Venv $venv $build
    Assert-True (Test-Path -LiteralPath $venvExe) 'The rebuild did not produce an environment.'
    Assert-True (-not (Test-Path -LiteralPath $stale)) 'The rebuild kept a file from the old environment.'
    Assert-True (-not (Test-Path -LiteralPath "$venv.old")) 'The rebuild left .venv.old behind.'

    # A run stopped mid-build leaves the complete environment in .venv.old.
    [System.IO.Directory]::Move($venv, "$venv.old")
    New-Item -ItemType Directory -Path $venv | Out-Null
    Set-Content -LiteralPath (Join-Path $venv 'partial') -Value ''
    Update-Venv $venv $build
    Assert-True (Test-Path -LiteralPath $venvExe) 'An interrupted run was not recovered.'
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $venv 'partial'))) 'A partial environment survived.'

    Write-Host 'Windows install configuration checks passed.'
}
finally {
    Remove-Item -LiteralPath $testDirectory -Recurse -Force
}
