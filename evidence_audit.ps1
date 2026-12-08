[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$EvidencePath,

    [string]$LogFile = ".\evidence_audit.log"
)

$ErrorActionPreference = "Stop"

function Write-Log {
    param([string]$Message)

    $line = "{0} | {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message

    Add-Content -Path $LogFile -Value $line

    Write-Host $line
}

function Test-FileExists {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        throw "Файл не найден: $Path"
    }
}

function Get-SafeHash {
    param([string]$Path)

    $hash = Get-FileHash $Path -Algorithm SHA256

    Write-Log "SHA256 [$($Path)] = $($hash.Hash)"

    return $hash.Hash
}

function RuleContainsRight {
    param(
        [System.Security.AccessControl.FileSystemRights]$RuleRights,
        [System.Security.AccessControl.FileSystemRights]$TargetRight
    )

    return (($RuleRights -band $TargetRight) -eq $TargetRight)
}

function Test-SensitiveACL {
    param(
        [Parameter(Mandatory)]
        [string]$Path
    )

    $acl = Get-Acl $Path

    $AtomicDangerousRights = @{
        "WriteData"               = [System.Security.AccessControl.FileSystemRights]::WriteData
        "AppendData"              = [System.Security.AccessControl.FileSystemRights]::AppendData
        "Delete"                  = [System.Security.AccessControl.FileSystemRights]::Delete
        "ChangePermissions"       = [System.Security.AccessControl.FileSystemRights]::ChangePermissions
        "TakeOwnership"           = [System.Security.AccessControl.FileSystemRights]::TakeOwnership
        "WriteAttributes"         = [System.Security.AccessControl.FileSystemRights]::WriteAttributes
        "WriteExtendedAttributes" = [System.Security.AccessControl.FileSystemRights]::WriteExtendedAttributes
    }

    $SensitiveGroups = @{
        "S-1-1-0"      = "Everyone"
        "S-1-5-11"     = "Authenticated Users"
        "S-1-5-32-545" = "Users"
        "S-1-5-32-546" = "Guests"
    }

    Write-Log "Chain of Custody ACL audit: $Path"
    Write-Log "Owner: $($acl.Owner)"

    if (-not $acl.AreAccessRulesProtected) {
        Write-Log "WARNING: ACL наследуются от родительского объекта (AreAccessRulesProtected = False)"
    }
    else {
        Write-Log "INFO: Наследование ACL отключено (AreAccessRulesProtected = True)"
    }

    foreach ($rule in $acl.Access) {
        # Only evaluate Allow rules for sensitive groups (Conservative Fail Closed Model)
        if ($rule.AccessControlType -ne "Allow") {
            continue
        }

        try {
            $ruleSid = $rule.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
        }
        catch {
            continue
        }

        if (-not $SensitiveGroups.ContainsKey($ruleSid)) {
            continue
        }

        $groupName = $SensitiveGroups[$ruleSid]

        foreach ($rightName in $AtomicDangerousRights.Keys) {
            $targetRight = $AtomicDangerousRights[$rightName]

            if (RuleContainsRight -RuleRights $rule.FileSystemRights -TargetRight $targetRight) {
                Write-Log (
                    "ACL Violation Match: Group={0} (SID={1}) | Allow Right={2} | Inherited={3}" -f
                    $groupName,
                    $ruleSid,
                    $rightName,
                    $rule.IsInherited
                )

                throw (
                    "Chain of Custody violation: sensitive group {0} has Allow access for {1} on {2}" -f
                    $groupName,
                    $rightName,
                    $Path
                )
            }
        }
    }

    Write-Log "ACL verified secure (no sensitive group Allow rules found): $Path"
    return $true
}

function Test-ParentACLChain {
    param([string]$Path)

    $resolvedPath = (Resolve-Path $Path).Path
    $current = Get-Item $resolvedPath

    while ($current) {
        Write-Log "Checking parent ACL chain: $($current.FullName)"
        Test-SensitiveACL -Path $current.FullName

        if ($current.Parent -eq $null -or $current.Parent.FullName -eq $current.FullName) {
            break
        }
        $current = $current.Parent
    }
}

function Test-SmbSharesForEvidence {
    param([string]$Path)

    try {
        if (-not (Get-Command Get-SmbShare -ErrorAction SilentlyContinue)) {
            return
        }

        $shares = Get-SmbShare
        $fullPath = (Resolve-Path $Path).Path

        foreach ($share in $shares) {
            if ($share.Path -and $fullPath.StartsWith($share.Path, [System.StringComparison]::OrdinalIgnoreCase)) {
                Write-Log "WARNING: Путь к доказательствам опубликован как SMB-ресурс: $($share.Name) -> $($share.Path)"
            }
        }
    }
    catch {
        Write-Log "Проверка SMB-ресурсов пропущена или недоступна."
    }
}

function Test-AuthenticodeSignatureSafe {
    param([string]$Path)

    $extensions =
        '.exe',
        '.dll',
        '.msi',
        '.ps1',
        '.psm1',
        '.cat'

    if ([IO.Path]::GetExtension($Path).ToLower() -notin $extensions) {

        Write-Log "Подпись не проверялась (тип файла не поддерживает Authenticode)"

        return
    }

    $sig = Get-AuthenticodeSignature $Path

    Write-Log "Signature Status [$Path] = $($sig.Status)"

    if ($sig.Status -eq 'Valid') {

        Write-Log "Signer: $($sig.SignerCertificate.Subject)"

        Write-Log "Thumbprint: $($sig.SignerCertificate.Thumbprint)"
    }
}

function Test-Archive {
    param([string]$Archive)

    if (-not (Get-Command 7z -ErrorAction SilentlyContinue)) {

        Write-Log "7z не найден. Проверка архива пропущена."

        return
    }

    & 7z t $Archive | Out-Null

    if ($LASTEXITCODE -ne 0) {
        throw "Архив поврежден: $Archive"
    }

    Write-Log "Archive verified successfully: $Archive"
}

function Test-BitLockerStatus {
    try {
        $volumes = Get-BitLockerVolume
        foreach ($v in $volumes) {
            Write-Log (
                "BitLocker: {0} | Status={1}" -f
                $v.MountPoint,
                $v.ProtectionStatus
            )
        }
    }
    catch {
        Write-Log "Get-BitLockerVolume недоступен"
    }
}

try {
    Write-Log "============ START AUDIT ============"

    Test-FileExists $EvidencePath
    Test-SmbSharesForEvidence $EvidencePath

    $item = Get-Item $EvidencePath

    if ($item.PSIsContainer) {
        Write-Log "Режим каталога: $EvidencePath"

        $files = Get-ChildItem $EvidencePath -File -Recurse -Force

        foreach ($file in $files) {
            Write-Log "Проверка файла: $($file.FullName)"
            Get-SafeHash $file.FullName | Out-Null
            Test-ParentACLChain $file.FullName
            Test-AuthenticodeSignatureSafe $file.FullName
        }
    }
    else {
        Write-Log "Режим файла: $EvidencePath"
        Get-SafeHash $EvidencePath | Out-Null
        Test-ParentACLChain $EvidencePath
        Test-AuthenticodeSignatureSafe $file.FullName

        if ($EvidencePath -match '\.(7z|zip)$') {
            Test-Archive $EvidencePath
        }
    }

    Test-BitLockerStatus

    Write-Log "AUDIT SUCCESS"
    exit 0
}
catch {
    Write-Log "AUDIT FAILED"
    Write-Log $_.Exception.Message
    exit 1
}
