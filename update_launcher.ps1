$target = "$env:USERPROFILE\opencode-launch-actor.ps1"
$newContent = @'
# Ator OpenCode Launcher — scoop current
. H:\Загрузки\MACHERET_SITE_DEPLOY\actor_bootstrap.ps1

$env:OPENAI_API_KEY     = Load-Secret "OPENAI_API_KEY"
$env:GEMINI_API_KEY     = Load-Secret "GEMINI_API_KEY"
$env:GROQ_API_KEY       = Load-Secret "GROQ_API_KEY"
$env:OPENROUTER_API_KEY = Load-Secret "OPENROUTER_API_KEY"
$env:GOOGLE_API_KEY     = Load-Secret "GOOGLE_API_KEY"

# Disable JSC JIT to avoid AVX crash/stack overflow on non-AVX CPUs
$env:JSC_useJIT = "0"

Write-Host "✅ OpenCode 1.14.33 · Ator ready" -ForegroundColor Green
& "$env:USERPROFILE\scoop\apps\opencode\current\opencode.exe" @args
'@
Set-Content -Path $target -Value $newContent -Encoding UTF8
Write-Host "Launcher updated successfully at $target" -ForegroundColor Green
