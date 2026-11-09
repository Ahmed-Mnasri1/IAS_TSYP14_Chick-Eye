# Writes a screenshot of every screen, light and dark, to build/screenshots.
# Needs CHROMEDRIVER set to a chromedriver matching the installed Chrome (see README).
$driver = Start-Process -FilePath $env:CHROMEDRIVER -ArgumentList '--port=4444' -PassThru -WindowStyle Hidden
try {
    flutter drive --driver=test_driver/screenshots.dart --target=integration_test/screenshots_test.dart `
        -d web-server --browser-name=chrome --headless --browser-dimension=412,915@2
    exit $LASTEXITCODE
} finally {
    Stop-Process -Id $driver.Id -ErrorAction SilentlyContinue
}
