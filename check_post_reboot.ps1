Write-Host "=== 1. ACTIVATION STATUS ==="
cscript //nologo C:\Windows\System32\slmgr.vbs /xpr

Write-Host "`n=== 2. KMS REGISTRY CHECK ==="
$sppRegPath = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform"
$kms = (Get-ItemProperty -Path $sppRegPath -Name "KeyManagementServiceName" -ErrorAction SilentlyContinue).KeyManagementServiceName
Write-Host "KeyManagementServiceName: $(if($kms){$kms}else{'(empty / correct)'})"

Write-Host "`n=== 3. DRIVE C: SPACE ==="
Get-PSDrive C | Select-Object Name, @{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}}, @{N='UsedGB';E={[math]::Round($_.Used/1GB,2)}} | Format-List

Write-Host "`n=== 4. SPPSVC STATUS ==="
Get-Service sppsvc | Select-Object Name, Status
