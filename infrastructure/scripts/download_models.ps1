# Downloads ONLY commercially permissible (MIT / Apache 2.0) model weights into services/vision/models.
# Does NOT download InsightFace ArcFace non-commercial weights.
$modelsDir = Join-Path $PSScriptRoot "..\..\services\vision\models"
New-Item -ItemType Directory -Force -Path $modelsDir | Out-Null

$files = @(
    @{
        Name = "face_detection_yunet_2023mar.onnx"
        License = "MIT (opencv_zoo)"
        Url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
    },
    @{
        Name = "face_recognition_sface_2021dec.onnx"
        License = "MIT (opencv_zoo)"
        Url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
    }
)

foreach ($f in $files) {
    $dest = Join-Path $modelsDir $f.Name
    Write-Host "Downloading $($f.Name) [$($f.License)]..."
    Invoke-WebRequest -Uri $f.Url -OutFile $dest
}
Write-Host "Done. For MiniFASNetV2.onnx (Apache 2.0), convert/export from Minivision Silent-Face-Anti-Spoofing and retain its NOTICE/LICENSE."
