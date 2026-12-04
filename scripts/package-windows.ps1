[CmdletBinding()]
param(
    [string]$Python = 'python.exe',
    [string]$PythonArchive,
    [switch]$RequireAppLocalVcRuntime,
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '..\dist')
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

function Assert-NativeSuccess([string]$Operation) {
    if ($LASTEXITCODE -ne 0) {
        throw "$Operation failed with exit code $LASTEXITCODE."
    }
}

function Find-VcRuntimeDirectory {
    $vsWhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vsWhere -PathType Leaf)) { return }
    $installations = & $vsWhere -all -products '*' -property installationPath
    foreach ($installation in $installations) {
        $redist = Join-Path $installation 'VC\Redist\MSVC'
        if (-not (Test-Path -LiteralPath $redist -PathType Container)) { continue }
        $versions = Get-ChildItem -LiteralPath $redist -Directory |
            Where-Object Name -Match '^\d+(\.\d+){1,3}$' |
            Sort-Object { [version]$_.Name } -Descending
        foreach ($version in $versions) {
            $crt = Join-Path $version.FullName 'x64\Microsoft.VC143.CRT'
            if (Test-Path -LiteralPath (Join-Path $crt 'msvcp140.dll') -PathType Leaf) {
                return $crt
            }
        }
    }
}

$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$pythonZip = 'python-3.12.10-embed-amd64.zip'
$pythonUrl = "https://www.python.org/ftp/python/3.12.10/$pythonZip"
$pythonSha256 = '4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3'
$package = 'AI-CAD-Windows-x64.zip'
$packageId = [guid]::NewGuid().ToString('N')
$tempDirectory = (Resolve-Path -LiteralPath ([IO.Path]::GetTempPath())).Path
$stage = Join-Path $tempDirectory "aicad-package-$packageId"
$bundle = Join-Path $stage 'AI-CAD'
$archiveTemp = Join-Path $output "$package.$packageId.tmp"
$checksumTemp = Join-Path $output "$package.sha256.$packageId.tmp"

if ($PythonArchive) {
    $sourceArchive = (Resolve-Path -LiteralPath $PythonArchive).Path
} else {
    $sourceArchive = Join-Path $stage $pythonZip
}

$node = Get-Command node.exe -ErrorAction Stop
$npm = Get-Command npm.cmd -ErrorAction Stop
$nodeInfo = & $node.Source -p 'JSON.stringify({ arch: process.arch, file: process.execPath, version: process.version, major: Number(process.versions.node.split(".")[0]) })' | ConvertFrom-Json
Assert-NativeSuccess 'Node.js discovery'
if ($nodeInfo.arch -ne 'x64' -or $nodeInfo.major -lt 22) {
    throw 'Package AI-CAD with a 64-bit Windows Node.js 22 or newer runtime.'
}

& $Python -c 'import struct, sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and struct.calcsize("P") == 8 else 1)'
Assert-NativeSuccess 'Python 3.12 x64 check'

try {
    New-Item -ItemType Directory -Path $bundle, $output -Force | Out-Null
    $tracked = & git -C $repo -c core.quotepath=false ls-files
    Assert-NativeSuccess 'Git file listing'
    $sourceFiles = $tracked | Where-Object {
        $_ -match '^(?:public|cad-latent|models|examples|docs|agents)/' -or
        ($_ -match '^scripts/' -and $_ -notmatch '^scripts/(?:test_|benchmark_|package-windows\.ps1$|smoke_)') -or
        $_ -match '^[^/]+\.(?:js|cmd|md)$' -or
        $_ -match '^(?:package(?:-lock)?\.json|requirements-(?:cadquery|usd-brep)\.txt)$'
    }
    # These two files may still be untracked during a local packaging test.
    $sourceFiles = @($sourceFiles) + @('scripts/start-aicad.ps1', 'scripts/smoke-deployment.mjs')
    foreach ($relative in $sourceFiles | Sort-Object -Unique) {
        $target = Join-Path $bundle $relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $repo $relative) -Destination $target
    }

    $guide = Get-Content -LiteralPath (Join-Path $bundle 'docs/windows-quickstart.md') -Raw -Encoding UTF8
    [IO.File]::WriteAllText((Join-Path $bundle '5分钟上手.md'), $guide.Replace('](getting-started.md)', '](docs/getting-started.md)'), [Text.UTF8Encoding]::new($false))

    $nodePath = Join-Path $bundle '.runtime\node'
    $pythonPath = Join-Path $bundle '.runtime\python'
    New-Item -ItemType Directory -Path $nodePath, $pythonPath | Out-Null
    Copy-Item -LiteralPath $nodeInfo.file -Destination (Join-Path $nodePath 'node.exe')
    $nodeLicense = Get-ChildItem -LiteralPath (Split-Path -Parent $nodeInfo.file) -File -Filter 'LICENSE*' | Select-Object -First 1
    if ($nodeLicense) {
        Copy-Item -LiteralPath $nodeLicense.FullName -Destination $nodePath
    } else {
        $licenseUrl = "https://raw.githubusercontent.com/nodejs/node/$($nodeInfo.version)/LICENSE"
        Invoke-WebRequest -Uri $licenseUrl -OutFile (Join-Path $nodePath 'LICENSE') -UseBasicParsing -TimeoutSec 30
    }

    if (-not $PythonArchive) {
        Write-Host "Downloading $pythonZip from Python.org"
        Invoke-WebRequest -Uri $pythonUrl -OutFile $sourceArchive -UseBasicParsing -TimeoutSec 120
    }
    $actualHash = (Get-FileHash -LiteralPath $sourceArchive -Algorithm SHA256).Hash
    if ($actualHash -ne $pythonSha256) {
        throw "Unexpected SHA-256 for $pythonZip. Expected $pythonSha256, got $actualHash."
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($sourceArchive, $pythonPath)
    # NLopt uses the standard MSVCP DLL name, which the Python embed ZIP does not include.
    $vcRuntime = Find-VcRuntimeDirectory
    if ($vcRuntime) {
        Get-ChildItem -LiteralPath $vcRuntime -Filter '*.dll' -File |
            Where-Object Name -Match '^(?:msvcp140|vcruntime140)[^.]*\.dll$' |
            Copy-Item -Destination $pythonPath -Force
    } elseif ($RequireAppLocalVcRuntime) {
        throw 'Install the Microsoft.VisualStudio.Component.VC.Redist.14.Latest component in Visual Studio to build an app-local x64 package.'
    } else {
        Write-Warning 'Using the system Visual C++ x64 Redistributable for this local build. GitHub release builds require the app-local runtime.'
    }
    [IO.File]::WriteAllLines((Join-Path $pythonPath 'python312._pth'), @(
        'python312.zip', '.', 'Lib\site-packages', '..\..\scripts', '..\..\scripts\mechanical', 'import site'
    ), [Text.Encoding]::ASCII)
    $sitePackages = Join-Path $pythonPath 'Lib\site-packages'
    Write-Host 'Installing Python wheels into the portable runtime'
    & $Python -m pip --disable-pip-version-check --no-input install '--only-binary=:all:' --no-compile --target $sitePackages -r (Join-Path $bundle 'requirements-cadquery.txt')
    Assert-NativeSuccess 'Python dependency installation'
    & (Join-Path $pythonPath 'python.exe') -c 'import cadquery, matplotlib; print("CadQuery", cadquery.__version__, "matplotlib", matplotlib.__version__)'
    Assert-NativeSuccess 'Packaged CadQuery import'

    Push-Location -LiteralPath $bundle
    try {
        & $npm.Source ci --omit=dev --no-audit --no-fund
        Assert-NativeSuccess 'npm dependency installation'
    } finally {
        Pop-Location
    }

    Write-Host "Creating $package"
    [IO.Compression.ZipFile]::CreateFromDirectory($bundle, $archiveTemp, [IO.Compression.CompressionLevel]::Optimal, $false)
    $archiveHash = (Get-FileHash -LiteralPath $archiveTemp -Algorithm SHA256).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText($checksumTemp, "$archiveHash  $package`n", [Text.Encoding]::ASCII)
    Move-Item -LiteralPath $archiveTemp -Destination (Join-Path $output $package) -Force
    Move-Item -LiteralPath $checksumTemp -Destination (Join-Path $output "$package.sha256") -Force
    Write-Host ('Portable package ready at ' + (Join-Path $output $package))
} finally {
    foreach ($temporary in @($archiveTemp, $checksumTemp)) {
        if (Test-Path -LiteralPath $temporary -PathType Leaf) {
            Remove-Item -LiteralPath $temporary -Force
        }
    }
    if (Test-Path -LiteralPath $stage -PathType Container) {
        $actualStage = (Resolve-Path -LiteralPath $stage).Path
        if ($actualStage -eq $stage -and (Split-Path -Parent $actualStage) -eq $tempDirectory) {
            Remove-Item -LiteralPath $actualStage -Recurse -Force
        }
    }
}
