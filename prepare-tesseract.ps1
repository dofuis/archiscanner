$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$vendor = Join-Path $root 'build\vendor\tesseract'
$executable = Join-Path $vendor 'tesseract.exe'
$data = Join-Path $vendor 'tessdata'
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

if (!(Test-Path $executable)) {
    $installer = Join-Path $root 'build\tesseract-setup.exe'
    $installerUrl = 'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe'
    Invoke-WebRequest $installerUrl -OutFile $installer
    $expectedHash = 'BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4'
    if ((Get-FileHash $installer -Algorithm SHA256).Hash -ne $expectedHash) {
        throw 'Tesseract installer checksum mismatch.'
    }
    $arguments = "/S /D=`"$vendor`""
    $process = Start-Process -FilePath $installer -ArgumentList $arguments -PassThru -Wait -WindowStyle Hidden
    if ($process.ExitCode -ne 0 -or !(Test-Path $executable)) {
        throw 'Tesseract installation failed.'
    }
}

New-Item -ItemType Directory -Force -Path $data | Out-Null
$frenchModel = Join-Path $data 'fra.traineddata'
if (!(Test-Path $frenchModel)) {
    Invoke-WebRequest 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/fra.traineddata' `
        -OutFile $frenchModel
}
$engineLicense = Join-Path $vendor 'LICENSE-tesseract.txt'
if (!(Test-Path $engineLicense)) {
    Invoke-WebRequest 'https://raw.githubusercontent.com/tesseract-ocr/tesseract/main/LICENSE' `
        -OutFile $engineLicense
}
$modelLicense = Join-Path $data 'LICENSE-tessdata.txt'
if (!(Test-Path $modelLicense)) {
    Invoke-WebRequest 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/LICENSE' `
        -OutFile $modelLicense
}
