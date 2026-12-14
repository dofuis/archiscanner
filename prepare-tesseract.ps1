$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$vendor = Join-Path $root 'build\vendor\tesseract'
$executable = Join-Path $vendor 'tesseract.exe'
$data = Join-Path $vendor 'tessdata'
if (!(Test-Path $executable)) {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'Tesseract-OCR'),
        (Join-Path ${env:ProgramFiles(x86)} 'Tesseract-OCR'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Tesseract-OCR')
    )
    $source = $candidates | Where-Object {
        $_ -and (Test-Path (Join-Path $_ 'tesseract.exe')) -and (Test-Path (Join-Path $_ 'tessdata'))
    } | Select-Object -First 1
    if (!$source) {
        $command = Get-Command tesseract.exe -ErrorAction SilentlyContinue
        if ($command) {
            $commandDirectory = Split-Path -Parent $command.Source
            if ((Test-Path (Join-Path $commandDirectory 'tesseract.exe')) -and
                (Test-Path (Join-Path $commandDirectory 'tessdata'))) {
                $source = $commandDirectory
            }
        }
    }
    if (!$source) {
        throw 'Tesseract was not found. Install 64-bit Tesseract OCR, then run this build again.'
    }

    New-Item -ItemType Directory -Force -Path $vendor | Out-Null
    Copy-Item (Join-Path $source 'tesseract.exe') $vendor -Force
    Get-ChildItem -Path $source -Filter '*.dll' -File | Copy-Item -Destination $vendor -Force
    Copy-Item (Join-Path $source 'tessdata') $vendor -Recurse -Force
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
