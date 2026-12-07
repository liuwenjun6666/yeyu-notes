$ErrorActionPreference = "Stop"
$previewData = Join-Path $env:TEMP ("yeyu-preview-" + [guid]::NewGuid().ToString("N"))
$profileDir = Join-Path $env:TEMP ("yeyu-browser-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $previewData | Out-Null
New-Item -ItemType Directory -Path $profileDir | Out-Null

$env:YEYU_DATA_DIR = $previewData
$env:YEYU_PORT = "8792"
$server = Start-Process "py" -ArgumentList "server.py" -WorkingDirectory (Get-Location) -PassThru -WindowStyle Hidden
$browser = $null

try {
  Start-Sleep -Seconds 1
  py tests/seed_preview.py "http://127.0.0.1:8792"

  $browser = Start-Process `
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" `
    -ArgumentList @(
      "--headless=new",
      "--disable-gpu",
      "--hide-scrollbars",
      "--remote-debugging-port=9226",
      "--remote-allow-origins=*",
      "--user-data-dir=$profileDir",
      "--window-size=1440,1000",
      "http://127.0.0.1:8792"
    ) `
    -PassThru `
    -WindowStyle Hidden
  Start-Sleep -Seconds 2

  $pages = Invoke-RestMethod "http://127.0.0.1:9226/json/list"
  $socketUrl = [string]($pages |
    Where-Object { $_.type -eq "page" -and $_.url -like "http://127.0.0.1:8792*" } |
    Select-Object -First 1 -ExpandProperty webSocketDebuggerUrl)
  Write-Output ("CDP endpoint: " + $socketUrl)
  $socket = [System.Net.WebSockets.ClientWebSocket]::new()
  $socket.ConnectAsync([uri]$socketUrl, [Threading.CancellationToken]::None).Wait()
  $script:cdpId = 0

  function Invoke-Cdp {
    param([string]$Method, [hashtable]$Params)
    $script:cdpId++
    $requestId = $script:cdpId
    $json = @{ id = $requestId; method = $Method; params = $Params } |
      ConvertTo-Json -Compress -Depth 12
    $bytes = [Text.Encoding]::UTF8.GetBytes($json)
    $socket.SendAsync(
      [ArraySegment[byte]]::new($bytes),
      [Net.WebSockets.WebSocketMessageType]::Text,
      $true,
      [Threading.CancellationToken]::None
    ).Wait()
    while ($true) {
      $builder = [Text.StringBuilder]::new()
      do {
        $buffer = New-Object byte[] 65536
        $result = $socket.ReceiveAsync(
          [ArraySegment[byte]]::new($buffer),
          [Threading.CancellationToken]::None
        ).Result
        [void]$builder.Append([Text.Encoding]::UTF8.GetString($buffer, 0, $result.Count))
      } while (!$result.EndOfMessage)
      $message = $builder.ToString() | ConvertFrom-Json
      if ($message.id -eq $requestId) { return $message }
    }
  }

  Invoke-Cdp "Runtime.evaluate" @{
    expression = "document.querySelector('#login-form input[name=email]').value='preview@example.com';document.querySelector('#login-form input[name=password]').value='preview-password';document.getElementById('login-form').requestSubmit();"
    awaitPromise = $false
  } | Out-Null
  Start-Sleep -Seconds 2

  $shot = Invoke-Cdp "Page.captureScreenshot" @{ format = "png"; fromSurface = $true }
  [IO.File]::WriteAllBytes(
    (Join-Path (Get-Location) "notes-preview.png"),
    [Convert]::FromBase64String($shot.result.data)
  )
  $socket.Dispose()
} finally {
  if ($browser -and !$browser.HasExited) { Stop-Process -Id $browser.Id -Force }
  if ($server -and !$server.HasExited) { Stop-Process -Id $server.Id -Force }
}
