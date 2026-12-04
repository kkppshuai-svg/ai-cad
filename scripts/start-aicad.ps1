[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$InstallOnly,
    [switch]$Foreground,
    [switch]$Stop,
    [string]$Python,
    [ValidateRange(0, 65535)][int]$Port = 0
)

$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$runtime = Join-Path $root '.runtime'
$portable = Test-Path -LiteralPath $runtime -PathType Container
$localUrl = 'http://127.0.0.1'
$logDir = Join-Path $root 'logs'
$portLog = Join-Path $logDir 'ai-cad-windows-port.log'
$stateLog = Join-Path $logDir 'ai-cad-windows-state.log'

function Find-Executable([string]$Name, [string]$Fallback) {
    $command = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    if ($Fallback -and (Test-Path -LiteralPath $Fallback -PathType Leaf)) { return $Fallback }
}

function Get-DependencyHash([string]$Path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead((Resolve-Path -LiteralPath $Path).Path)
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
    finally { $stream.Dispose(); $sha.Dispose() }
}

function Invoke-Step([string]$Executable, [string[]]$Arguments, [string]$Failure) {
    & $Executable @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Failure (exit code $LASTEXITCODE)." }
}

function Test-Python312([string]$Executable, [string[]]$Options) {
    if (-not $Executable -or $Executable -match '\\WindowsApps\\python(?:3(?:\.12)?)?\.exe$') { return $false }
    try {
        $version = & $Executable @Options -I -c 'import platform, sys; print(sys.version_info.major, sys.version_info.minor, platform.machine().lower())' 2>$null
        return $LASTEXITCODE -eq 0 -and $version -match '^3 12 (amd64|x86_64)$'
    } catch { return $false }
}

function Test-CadQuery([string]$Executable) {
    if (-not $Executable) { return $false }
    try {
        & $Executable -I -c 'import cadquery, OCP, matplotlib' 1>$null 2>$null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

function Assert-CadQuery([string]$Executable) {
    $ErrorActionPreference = 'Continue'
    $details = & $Executable -I -c 'import cadquery, OCP, matplotlib' 2>&1
    if ($LASTEXITCODE -eq 0) { return }
    $message = "CadQuery could not be imported with $Executable." + [Environment]::NewLine + ($details | Out-String)
    if ($message -match 'DLL load failed|MSVCP140|VCRUNTIME140') {
        $message += 'For a missing MSVC DLL, use the Microsoft Visual C++ x64 Redistributable: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist'
    }
    throw $message
}

function Install-SourceDependencies([string]$Node, [string]$NodeVersion, [string]$ConfiguredPython) {
    if ($Python) {
        $basePython = Find-Executable $Python $Python
        if (-not (Test-Python312 $basePython @())) { throw 'Specify a Windows x64 Python 3.12 executable with -Python.' }
    }
    $three = 'node_modules/three/build/three.module.js'
    $npmStamp = 'node_modules/.aicad-npm-stamp'
    $npmKey = "$NodeVersion $(Get-DependencyHash 'package-lock.json')"
    if (-not (Test-Path -LiteralPath $three -PathType Leaf) -or
        -not (Test-Path -LiteralPath $npmStamp -PathType Leaf) -or
        ([string](Get-Content -LiteralPath $npmStamp -Raw)).Trim() -ne $npmKey) {
        $npm = Join-Path (Split-Path $Node -Parent) 'npm.cmd'
        if (-not (Test-Path -LiteralPath $npm -PathType Leaf)) { $npm = Find-Executable 'npm.cmd' '' }
        if (-not $npm) { throw 'npm.cmd is missing. Reinstall Node.js with npm, or use the portable GitHub release.' }
        Write-Host 'Installing web dependencies from package-lock.json ...'
        Invoke-Step $npm @('ci', '--no-audit', '--no-fund', '--prefer-offline') 'npm install failed'
        Set-Content -LiteralPath $npmStamp -Value $npmKey -Encoding ASCII
    }

    if (-not $Python -and $ConfiguredPython -and (Test-CadQuery $ConfiguredPython)) { return $ConfiguredPython }
    $venv = Join-Path $root '.venv-cadquery'
    $venvPython = Join-Path $venv 'Scripts/python.exe'
    if (-not (Test-Python312 $venvPython @())) {
        $options = @()
        if (-not $basePython) {
            $basePython = Find-Executable 'py.exe' ''
            if (Test-Python312 $basePython @('-3.12')) {
                $options = @('-3.12')
            } else {
                $basePython = Find-Executable 'python.exe' ''
                if (-not (Test-Python312 $basePython @()) -and $env:LOCALAPPDATA) {
                    $basePython = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python312/python.exe'
                }
            }
        }
        if (-not (Test-Python312 $basePython $options)) {
            throw 'Install Windows x64 Python 3.12 or use the portable GitHub release.'
        }
        Write-Host 'Creating the local Python environment ...'
        $venvOptions = @('-m', 'venv')
        if (Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg')) { $venvOptions += '--upgrade' }
        Invoke-Step $basePython ($options + $venvOptions + $venv) 'Python environment creation failed'
    }

    $pipStamp = Join-Path $venv '.aicad-pip-stamp'
    $pipKey = Get-DependencyHash 'requirements-cadquery.txt'
    if (-not (Test-Path -LiteralPath $pipStamp -PathType Leaf) -or
        ([string](Get-Content -LiteralPath $pipStamp -Raw)).Trim() -ne $pipKey -or
        -not (Test-Path -LiteralPath (Join-Path $venv 'Lib/site-packages/cadquery/__init__.py'))) {
        Write-Host 'Installing CadQuery and native dependencies ...'
        Invoke-Step $venvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', 'requirements-cadquery.txt') 'CadQuery install failed'
        Assert-CadQuery $venvPython
        Set-Content -LiteralPath $pipStamp -Value $pipKey -Encoding ASCII
    }
    return $venvPython
}

function Test-OwnedServer([int]$Candidate, [int]$ProcessId = 0) {
    try {
        $health = Invoke-RestMethod -Uri "$($localUrl):$Candidate/api/health" -UseBasicParsing -TimeoutSec 1
        return $health.ok -eq $true -and $health.service -eq 'ai-cad' -and $health.runtimeId -ceq $runtimeId -and (-not $ProcessId -or $health.pid -eq $ProcessId)
    } catch { return $false }
}

function Stop-LocalServer {
    if (-not (Test-Path -LiteralPath $stateLog -PathType Leaf)) {
        Write-Host 'No server launched by this copy is running.'
        return
    }
    $state = Get-Content -LiteralPath $stateLog -Raw | ConvertFrom-Json
    $processId = 0
    $processStart = 0L
    $processPort = 0
    if (-not [int]::TryParse($state.processId, [ref]$processId) -or $processId -lt 1 -or
        -not [long]::TryParse($state.startTicks, [ref]$processStart) -or
        -not [int]::TryParse($state.port, [ref]$processPort) -or $processPort -lt 1 -or $processPort -gt 65535) {
        throw "Invalid state file. No process was stopped. $stateLog"
    }
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if (-not $process -or $process.StartTime.ToUniversalTime().Ticks -ne $processStart) {
        Remove-Item -LiteralPath $stateLog
        Write-Host 'No server launched by this copy is running.'
        return
    }
    if (-not (Test-OwnedServer $processPort $processId)) {
        throw "Could not verify the server identity on port $processPort. No process was stopped."
    }
    $process.Kill()
    if (-not $process.WaitForExit(5000)) { throw "The server did not stop on port $processPort." }
    Remove-Item -LiteralPath $stateLog
    Write-Host "AI-CAD stopped on port $processPort."
}

function Test-FreePort([int]$Candidate) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Candidate)
    try {
        $listener.Start()
        return $true
    } catch [Net.Sockets.SocketException] {
        return $false
    } finally { $listener.Stop() }
}

$hash = [Security.Cryptography.SHA256]::Create()
try {
    $runtimeId = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($root.ToLowerInvariant()))).Replace('-', '').ToLowerInvariant()
} finally { $hash.Dispose() }
$mutex = [Threading.Mutex]::new($false, "Local\AI-CAD-$runtimeId")
$hasLock = $false
$startedProcess = $null
$launchPort = $null
Push-Location -LiteralPath $root
try {
    try { $hasLock = $mutex.WaitOne([TimeSpan]::FromMinutes(15)) }
    catch [Threading.AbandonedMutexException] { $hasLock = $true }
    if (-not $hasLock) { throw 'This copy is still being initialized in another window.' }
    if ($Stop) {
        Stop-LocalServer
        return
    }

    if ($portable) {
        $node = Join-Path $runtime 'node/node.exe'
        $cadPython = Join-Path $runtime 'python/python.exe'
        $cadPackage = Join-Path $runtime 'python/Lib/site-packages/cadquery/__init__.py'
        if (-not (Test-Path -LiteralPath $node -PathType Leaf) -or
            -not (Test-Path -LiteralPath $cadPython -PathType Leaf) -or
            -not (Test-Path -LiteralPath $cadPackage -PathType Leaf) -or
            -not (Test-Path -LiteralPath 'node_modules/three/build/three.module.js' -PathType Leaf)) {
            throw 'The portable package is incomplete. Extract the entire GitHub release ZIP to a writable folder.'
        }
    } else {
        $node = Find-Executable 'node.exe' (Join-Path $env:ProgramFiles 'nodejs/node.exe')
        if (-not $node) { throw 'Install Node.js 20 or newer, or use the portable GitHub release.' }
    }
    $nodeVersion = & $node --version
    if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch '^v(\d+)\.') { throw 'Node.js could not start.' }
    if ([int]$Matches[1] -lt 20) { throw 'Node.js 20 or newer is required.' }
    $configJson = & $node --input-type=module -e "import {loadEnvFile} from './runtime-process.js'; await loadEnvFile('.env.local'); console.log(JSON.stringify({port:process.env.PORT, python:process.env.CADQUERY_PYTHON}));"
    if ($LASTEXITCODE -ne 0) { throw 'Unable to read the local AI-CAD configuration.' }
    $config = $configJson | ConvertFrom-Json

    $storedPort = 0
    if (Test-Path -LiteralPath $portLog -PathType Leaf) {
        [void][int]::TryParse(([string](Get-Content -LiteralPath $portLog -Raw)).Trim(), [ref]$storedPort)
    }
    $configuredPort = 0
    if ($Port) { $configuredPort = $Port }
    elseif ($config.port) { [void][int]::TryParse($config.port, [ref]$configuredPort) }
    $ports = @($configuredPort, $storedPort, 3101, 3102, 3103, 3110) |
        Where-Object { $_ -gt 0 -and $_ -le 65535 } | Select-Object -Unique

    if (-not $InstallOnly) {
        $launchPort = $ports | Where-Object { -not (Test-FreePort $_) -and (Test-OwnedServer $_) } | Select-Object -First 1
    }
    if (-not $launchPort) {
        if (-not $portable) { $cadPython = Install-SourceDependencies $node $nodeVersion $config.python }
        if ($InstallOnly) {
            Assert-CadQuery $cadPython
            Write-Host "Dependencies ready. Node $nodeVersion, CadQuery $cadPython"
            return
        }

        New-Item -Path $logDir -ItemType Directory -Force | Out-Null
        $savedEnvironment = @{}
        foreach ($name in 'HOST', 'PORT', 'CADQUERY_PYTHON', 'AICAD_RUNTIME_ID', 'PYTHONUTF8') {
            $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name)
        }
        try {
            $env:HOST = '127.0.0.1'
            $env:CADQUERY_PYTHON = $cadPython
            $env:AICAD_RUNTIME_ID = $runtimeId
            $env:PYTHONUTF8 = '1'
            foreach ($candidate in $ports) {
                if (-not (Test-FreePort $candidate)) { continue }
                $env:PORT = [string]$candidate
                $startedProcess = Start-Process -FilePath $node -ArgumentList 'server.js' -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'ai-cad.log') -RedirectStandardError (Join-Path $logDir 'ai-cad-error.log')
                $until = [DateTime]::UtcNow.AddSeconds(25)
                while (-not $startedProcess.HasExited -and [DateTime]::UtcNow -lt $until) {
                    if (Test-OwnedServer $candidate $startedProcess.Id) {
                        $launchPort = $candidate
                        Set-Content -LiteralPath $portLog -Value $candidate -Encoding ASCII
                        @{
                            processId = [string]$startedProcess.Id
                            startTicks = [string]$startedProcess.StartTime.ToUniversalTime().Ticks
                            port = [string]$candidate
                        } | ConvertTo-Json -Compress | Set-Content -LiteralPath $stateLog -Encoding ASCII
                        break
                    }
                    Start-Sleep -Milliseconds 150
                }
                if ($launchPort) { break }
                if (-not $startedProcess.HasExited) { $startedProcess.Kill() }
                $lastError = Get-Content -LiteralPath (Join-Path $logDir 'ai-cad-error.log') -Raw -ErrorAction SilentlyContinue
                if ($lastError -notmatch 'EADDRINUSE') { break }
            }
        } finally {
            foreach ($name in $savedEnvironment.Keys) {
                [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name])
            }
        }
    }
    if (-not $launchPort) {
        $errorLog = Join-Path $logDir 'ai-cad-error.log'
        Get-Content -LiteralPath $errorLog -Tail 12 -ErrorAction SilentlyContinue | Write-Host
        throw "AI-CAD could not start. See $errorLog."
    }
    $url = "$($localUrl):$launchPort"
    Write-Host "AI-CAD ready: $url"
    if (-not $NoBrowser) { Start-Process $url }
} finally {
    Pop-Location
    if ($hasLock) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}

if ($Foreground -and $startedProcess) {
    try { Wait-Process -InputObject $startedProcess }
    finally { if (-not $startedProcess.HasExited) { $startedProcess.Kill() } }
}
