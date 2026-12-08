param(
  [Parameter(Mandatory = $true)][string]$Prompt,
  [string]$RouterBase = "http://127.0.0.1:8000/v1",
  [string]$ModelAlias = "free-auto",
  [int]$MaxAttempts = 4
)
$env:NO_PROXY = "*"
$env:HTTP_PROXY = ""
$env:HTTPS_PROXY = ""
$env:OPENAI_BASE_URL = $RouterBase
$env:LOCAL_MODEL_ROUTER_URL = $RouterBase
$env:LOCAL_MODEL_ALIAS = $ModelAlias

$geminiApp = Get-Command -Name "gemini" -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1

function Get-RouterModels {
  param([string]$BaseUrl)
  try {
    $raw = curl.exe -s -S --noproxy "*" --max-time 5 "$BaseUrl/models" 2>$null
    if ($LASTEXITCODE -eq 0 -and $raw) {
      $parsed = $raw | ConvertFrom-Json -ErrorAction SilentlyContinue
      if ($parsed -and $parsed.data) {
        return @($parsed.data | ForEach-Object { $_.id } | Where-Object { $_ })
      }
    }
  } catch {}
  return @()
}

for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
  Write-Host "[attempt $attempt/$MaxAttempts] Querying router $RouterBase (model=$ModelAlias)..."
  $models = @(Get-RouterModels -BaseUrl $RouterBase)
  if ($models.Count -eq 0) {
    Write-Warning "Router unavailable or returned no models on attempt $attempt; retrying..."
    Start-Sleep -Seconds ([Math]::Min(5, $attempt * 2))
    continue
  }

  $candidates = @()
  if ($ModelAlias -and $ModelAlias -ne "free-auto") {
    $candidates += $ModelAlias
  }
  foreach ($m in $models) {
    if ($candidates -notcontains $m) {
      $candidates += $m
    }
  }

  if ($geminiApp -and $geminiApp.Source) {
    & $geminiApp.Source -p $Prompt
    if ($LASTEXITCODE -eq 0) { exit 0 }
    Write-Warning "External gemini CLI exited with code $LASTEXITCODE; falling back across router models..."
  }

  foreach ($candModel in $candidates) {
    Write-Host "  -> Trying free/candidate model via router: $candModel"
    $payload = @{
      model    = $candModel
      messages = @(@{ role = "user"; content = $Prompt })
    } | ConvertTo-Json -Depth 4

    $respRaw = curl.exe -s -S --noproxy "*" --max-time 45 -X POST "$RouterBase/chat/completions" `
      -H "Content-Type: application/json" -d $payload 2>&1

    if ($LASTEXITCODE -eq 0 -and $respRaw) {
      $respObj = $respRaw | ConvertFrom-Json -ErrorAction SilentlyContinue
      if ($respObj -and $respObj.choices -and $respObj.choices.Count -gt 0) {
        $content = $respObj.choices[0].message.content
        if ($content) {
          Write-Output "[$candModel] $content"
          exit 0
        }
      }
      if ($respObj -and $respObj.error) {
        Write-Warning "Model $candModel returned error: $($respObj.error.message)"
      } else {
        Write-Warning "Model $candModel returned empty/unparsed response; switching to next model..."
      }
    } else {
      Write-Warning "Request for model $candModel failed; switching to next model..."
    }
  }

  Start-Sleep -Seconds ([Math]::Min(5, $attempt * 2))
}
exit 1
