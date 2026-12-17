$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$assetDir = Join-Path $projectRoot "assets"
$buildDir = Join-Path $projectRoot "build"
$workDir = Join-Path $buildDir "work"
$distDir = Join-Path $projectRoot "dist"
$appPath = Join-Path $projectRoot "diablo_skill_controller.py"
$logoPng = Join-Path $assetDir "diablo_skill_controller.png"
$iconPath = Join-Path $assetDir "diablo_skill_controller.ico"
$versionPath = Join-Path $projectRoot "VERSION"
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction Stop).Source
}

& $python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is not installed in $python. Install it with: python -m pip install pyinstaller"
}

$version = (Get-Content $versionPath -Raw).Trim()
if ($version -notmatch '^(?<major>\d+)\.(?<minor>\d+)\.(?<patch>\d+)$') {
        throw "VERSION must use major.minor.patch format, for example 1.2.3."
}
$major = [int]$Matches.major
$minor = [int]$Matches.minor
$patch = [int]$Matches.patch
if (@($major, $minor, $patch) | Where-Object { $_ -gt 65535 }) {
        throw "Each VERSION component must be at most 65535 for Windows file metadata."
}
$versionTuple = "($major, $minor, $patch, 0)"
$versionInfoPath = Join-Path $buildDir "version_info.txt"
$versionInfo = @"
VSVersionInfo(
    ffi=FixedFileInfo(
        filevers=$versionTuple,
        prodvers=$versionTuple,
        mask=0x3f,
        flags=0x0,
        OS=0x4,
        fileType=0x1,
        subtype=0x0,
        date=(0, 0)
    ),
    kids=[
        StringFileInfo(
            [StringTable('040904B0', [
                StringStruct('CompanyName', 'AutoSkill'),
                StringStruct('FileDescription', 'Diablo III Skill Controller'),
                StringStruct('FileVersion', '$version'),
                StringStruct('InternalName', 'DiabloSkillController'),
                StringStruct('OriginalFilename', 'DiabloSkillController.exe'),
                StringStruct('ProductName', 'Diablo III Skill Controller'),
                StringStruct('ProductVersion', '$version')
            ])]
        ),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])
    ]
)
"@
New-Item -ItemType Directory -Path $assetDir, $buildDir, $workDir, $distDir -Force | Out-Null
Set-Content -Path $versionInfoPath -Value $versionInfo -Encoding ASCII

Add-Type -AssemblyName System.Drawing

$bitmap = [System.Drawing.Bitmap]::new(256, 256, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.Clear([System.Drawing.Color]::FromArgb(23, 27, 29))

$ivory = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(242, 240, 232))
$ember = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(229, 110, 82))
$ring = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(217, 164, 65), 12)
$graphics.DrawEllipse($ring, 52, 52, 152, 152)

$nodes = @(
    [System.Drawing.Point[]]@([System.Drawing.Point]::new(128, 29), [System.Drawing.Point]::new(141, 52), [System.Drawing.Point]::new(115, 52)),
    [System.Drawing.Point[]]@([System.Drawing.Point]::new(227, 128), [System.Drawing.Point]::new(204, 141), [System.Drawing.Point]::new(204, 115)),
    [System.Drawing.Point[]]@([System.Drawing.Point]::new(128, 227), [System.Drawing.Point]::new(115, 204), [System.Drawing.Point]::new(141, 204)),
    [System.Drawing.Point[]]@([System.Drawing.Point]::new(29, 128), [System.Drawing.Point]::new(52, 115), [System.Drawing.Point]::new(52, 141))
)
foreach ($node in $nodes) {
    $graphics.FillPolygon($ivory, $node)
}

$spark = [System.Drawing.Point[]]@(
    [System.Drawing.Point]::new(143, 70),
    [System.Drawing.Point]::new(88, 140),
    [System.Drawing.Point]::new(122, 140),
    [System.Drawing.Point]::new(111, 185),
    [System.Drawing.Point]::new(168, 112),
    [System.Drawing.Point]::new(134, 112)
)
$graphics.FillPolygon($ember, $spark)
$bitmap.Save($logoPng, [System.Drawing.Imaging.ImageFormat]::Png)

$iconSizes = @(16, 32, 48, 64, 128, 256)
$iconFrames = [System.Collections.Generic.List[object]]::new()
foreach ($size in $iconSizes) {
    $frame = [System.Drawing.Bitmap]::new($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $frameGraphics = [System.Drawing.Graphics]::FromImage($frame)
    $frameGraphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $frameGraphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $frameGraphics.DrawImage($bitmap, 0, 0, $size, $size)
    $frameStream = [System.IO.MemoryStream]::new()
    $frame.Save($frameStream, [System.Drawing.Imaging.ImageFormat]::Png)
    $iconFrames.Add([pscustomobject]@{ Size = $size; Data = $frameStream.ToArray() })
    $frameStream.Dispose()
    $frameGraphics.Dispose()
    $frame.Dispose()
}

$iconStream = [System.IO.File]::Create($iconPath)
$iconWriter = [System.IO.BinaryWriter]::new($iconStream)
try {
    $iconWriter.Write([UInt16]0)
    $iconWriter.Write([UInt16]1)
    $iconWriter.Write([UInt16]$iconFrames.Count)

    $imageOffset = 6 + 16 * $iconFrames.Count
    foreach ($iconFrame in $iconFrames) {
        $dimension = if ($iconFrame.Size -eq 256) { [byte]0 } else { [byte]$iconFrame.Size }
        $iconWriter.Write($dimension)
        $iconWriter.Write($dimension)
        $iconWriter.Write([byte]0)
        $iconWriter.Write([byte]0)
        $iconWriter.Write([UInt16]1)
        $iconWriter.Write([UInt16]32)
        $iconWriter.Write([UInt32]$iconFrame.Data.Length)
        $iconWriter.Write([UInt32]$imageOffset)
        $imageOffset += $iconFrame.Data.Length
    }

    foreach ($iconFrame in $iconFrames) {
        $iconWriter.Write([byte[]]$iconFrame.Data)
    }
}
finally {
    $iconWriter.Dispose()
    $graphics.Dispose()
    $ring.Dispose()
    $ivory.Dispose()
    $ember.Dispose()
    $bitmap.Dispose()
}

Push-Location $projectRoot
try {
    & $python -m PyInstaller `
        --noconfirm `
        --onefile `
        --windowed `
        --name "DiabloSkillController" `
        --icon $iconPath `
        --add-data "$logoPng;assets" `
        --add-data "$versionPath;." `
        --version-file $versionInfoPath `
        --distpath $distDir `
        --workpath $workDir `
        --specpath $buildDir `
        $appPath
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

Write-Host "Portable app created: $(Join-Path $distDir 'DiabloSkillController.exe')"