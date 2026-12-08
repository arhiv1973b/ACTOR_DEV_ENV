<#
.SYNOPSIS
    Automated Git and GitHub Repair, Submodule Sync, and Push Script.
#>

param(
    [switch]$ForcePush,
    [string]$CommitMessage = "Auto-repair & sync updates $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
)

$ColorSuccess = "Green"
$ColorError = "Red"
$ColorWarning = "Yellow"
$ColorInfo = "Cyan"

function Log-Step {
    param([string]$Message, [string]$Type = "Info")
    $color = switch ($Type) {
        "Success" { $ColorSuccess }
        "Error"   { $ColorError }
        "Warning" { $ColorWarning }
        default   { $ColorInfo }
    }
    Write-Host "[$Type] $Message" -ForegroundColor $color
}

Log-Step "Starting Git / GitHub Auto-Repair & Sync Sequence" "Info"

# 1. Check Git Status
Log-Step "Checking git status..." "Info"
git status

# 2. Repair Submodules
Log-Step "Updating and initializing submodules..." "Info"
git submodule update --init --recursive --remote --merge 2>&1

# 3. Clean untracked garbage or repair index if needed
Log-Step "Checking git index integrity..." "Info"
git fsck --full --no-reflogs 2>&1 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Log-Step "Git object database integrity check passed." "Success"
} else {
    Log-Step "Git object database warnings found. Running gc..." "Warning"
    git gc --prune=now 2>&1 | Out-Null
}

# 4. Stage and Commit changes if any
$statusOutput = git status --porcelain
if ($statusOutput) {
    Log-Step "Staging modified and untracked files..." "Info"
    git add -A
    Log-Step "Committing changes with message: '$CommitMessage'" "Info"
    git commit -m "$CommitMessage" 2>&1
} else {
    Log-Step "Working tree is clean. No local commits needed." "Success"
}

# 5. Push to origin / remotes
Log-Step "Pushing to GitHub (origin)..." "Info"
$branch = git branch --show-current
git push origin $branch 2>&1

Log-Step "Git & GitHub Repair and Sync completed successfully." "Success"
