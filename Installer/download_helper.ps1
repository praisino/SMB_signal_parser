# Download SMB Signal parser
Write-Host 'Downloading SMB Signal parser...'
$parserUrl = "https://storage.googleapis.com/smartmarketbuddy/main_app/SMB_signal_parser-main.zip"
Invoke-WebRequest -Uri $parserUrl -OutFile $args[0]

# Download tesseract
Write-Host 'Downloading tesseract-portable...'
$tesseractUrl = "https://storage.googleapis.com/smartmarketbuddy/image_parser/tesseract-portable.zip"
Invoke-WebRequest -Uri $tesseractUrl -OutFile $args[1]
