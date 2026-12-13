# run_pipeline.ps1 - one command for the whole chain on Windows:
#   update the project -> download free assets (Poly Haven) -> install the BlenderKit picks ->
#   build the .blend -> render
#
# Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1              # everything, full quality (slow)
#   powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1 -Quick       # half size, 128 samples, UA-01 only
#   powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1 -Search      # refresh the BlenderKit candidates first
#   powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1 -Views stills  # exteriors instead of interiors
#   ... -Only UA-01,UA-03                                                    # just these cameras
#   ... -NoRender                                                            # stop after the build
#   ... -TexLimit 1024                                                       # less memory (default 2048, 1024 with -Quick)
#
# BlenderKit picks: renders\blenderkit\picks.html shows the candidates, renders\blenderkit\picks.txt holds the
# choice per kind (edit the numbers, 0 = keep the placeholder). Re-running only downloads what changed.

param(
    [switch]$Quick,
    [switch]$Search,
    [switch]$NoRender,
    [string]$Views = "refs",
    [string]$Only = "",
    [string]$TexLimit = "",
    [string]$Blender = "D:\New Folder\blender.exe"
)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Step($text) { Write-Host "`n=== $text ===" -ForegroundColor Cyan }
function Check($what) { if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $what (exit $LASTEXITCODE)" -ForegroundColor Red; exit 1 } }

$py = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "" }
if (-not $py) { Write-Host "Python not found: install it from python.org (tick 'Add to PATH')" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $Blender)) { Write-Host "Blender not found at $Blender - pass -Blender <path to blender.exe>" -ForegroundColor Red; exit 1 }

if (Test-Path .git) {
    Step "1/5 Update the project"
    git pull
    Check "git pull"
} else {
    Write-Host "(not a git copy - skipping update)"
}

Step "2/5 Free textures, sky, trees and furniture from Poly Haven"
& $py blender/fetch_assets.py
Check "fetch_assets.py"

Step "3/5 BlenderKit furniture and palms"
if ($Search -or -not (Test-Path renders/blenderkit/candidates.json)) {
    & $py blender/blenderkit_picker.py search
    Check "blenderkit_picker.py search"
}
& $py blender/blenderkit_picker.py install
Check "blenderkit_picker.py install"

Step "4/5 Build the scene"
& $Blender -b -P blender/build_all.py
Check "build_all.py"

if ($NoRender) { Write-Host "`nBuilt: blender\out\meridian_detailed.blend"; exit 0 }

Step "5/5 Render ($Views)"
$bargs = @("-b", "blender/out/meridian_detailed.blend", "-P", "blender/render_views.py", "--", $Views)
if ($Quick) {
    $bargs += @("--pct", "50", "--samples", "128")
    if (-not $Only) { $Only = "UA-01" }
}
if ($Only) { $bargs += @("--only", $Only) }
if ($TexLimit) { $bargs += @("--texlimit", $TexLimit) }
& $Blender @bargs
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nThe render stopped. 'Calloc returns null' / EXCEPTION_ACCESS_VIOLATION means Blender ran out of memory:" -ForegroundColor Yellow
    Write-Host "  - close other programs (browsers, Twinmotion) and run again with -TexLimit 1024" -ForegroundColor Yellow
    Write-Host "  - Windows: Settings > System > About > Advanced system settings > Performance > Advanced > Virtual memory:" -ForegroundColor Yellow
    Write-Host "    let Windows manage the page file (or set 16384-32768 MB) on a drive with free space" -ForegroundColor Yellow
}
Check "render_views.py"
Write-Host "`nDone. Images are in renders\$Views\" -ForegroundColor Green
