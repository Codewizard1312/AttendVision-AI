# Downloads ONLY commercially permissible (MIT / Apache 2.0) model weights into services/vision/models.
# Does NOT download InsightFace ArcFace non-commercial weights.
$modelsDir = Join-Path $PSScriptRoot "..\..\services\vision\models"
New-Item -ItemType Directory -Force -Path $modelsDir | Out-Null

$files = @(
    @{
        Name = "face_detection_yunet_2023mar.onnx"
        License = "MIT (opencv_zoo)"
        Url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
        Sha256 = ""
    },
    @{
        Name = "face_recognition_sface_2021dec.onnx"
        License = "MIT (opencv_zoo)"
        Url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
        Sha256 = ""
    },
    @{
        Name = "MiniFASNetV2.onnx"
        License = "Apache 2.0 (Minivision Silent-Face-Anti-Spoofing)"
        Url = "https://huggingface.co/garciafido/minifasnet-v2-anti-spoofing-onnx/resolve/main/minifasnet_v2.onnx"
        Sha256 = "d7b3cd9ba8a7ceb13baa8c4720902e27ca3112eff52f926c08804af6b6eecc7b"
    },
    @{
        Name = "MiniFASNetV2_APACHE2_LICENSE.txt"
        License = "Apache 2.0 License Notice"
        Url = "https://huggingface.co/garciafido/minifasnet-v2-anti-spoofing-onnx/raw/main/LICENSE"
        Sha256 = ""
    }
)

foreach ($f in $files) {
    $dest = Join-Path $modelsDir $f.Name
    Write-Host "Downloading $($f.Name) [$($f.License)]..."
    Invoke-WebRequest -UseBasicParsing -Uri $f.Url -OutFile $dest
    if ($f.Sha256) {
        $actual = (Get-FileHash $dest -Algorithm SHA256).Hash.ToLower()
        if ($actual -ne $f.Sha256) {
            throw "SHA-256 mismatch for $($f.Name): expected $($f.Sha256), got $actual"
        }
        Write-Host "  SHA-256 verified: $actual"
    }
}
Write-Host "All commercially safe ONNX models and license notices installed."
