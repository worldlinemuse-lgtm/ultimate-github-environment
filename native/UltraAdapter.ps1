# Uses stock PowerShell Ultra exported commands. Does not replace the installed module.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$ModulePath,[string]$Query='')
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$WarningPreference='SilentlyContinue'
$InformationPreference='SilentlyContinue'
try {
  Import-Module -Name $ModulePath -Force -ErrorAction Stop | Out-Null
  $status=PowerShellUltra\Get-PUStatus
  $matches=@()
  if ($Query.Trim()) {
    $matches=@(PowerShellUltra\Find-PUCommand -Query $Query -Limit 12)
  }
  [pscustomobject]@{status=$status;matches=$matches;query=$Query} | ConvertTo-Json -Depth 8 -Compress
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
