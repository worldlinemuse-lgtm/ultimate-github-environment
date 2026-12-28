# Optional adapter module; stock PowerShellUltra is neither replaced nor weakened.
function Invoke-PUToolLabRequest {
 [CmdletBinding()]
 param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][ValidateSet('discover','describe','invoke')][string]$Operation,[hashtable]$Request=@{},[string]$Godot='',[string]$Ultra='')
 $python=Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
 if(-not $python){$python=Get-Command python3 -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1}
 if(-not $python){throw 'Python 3.9+ is required'}
 $cli=Join-Path (Split-Path $PSScriptRoot -Parent) 'native/cli.py'
 $argsList=@($cli,'--workspace',$Workspace)
 if($Godot){$argsList+=@('--godot',$Godot)}
 if($Ultra){$argsList+=@('--ultra',$Ultra)}
 $argsList+=$Operation
 $oldEncoding=$OutputEncoding
 try {
  $OutputEncoding=[System.Text.UTF8Encoding]::new($false)
  $json=ConvertTo-Json -InputObject $Request -Depth 15 -Compress
  $lines=@($json | & $python.Source @argsList)
  $exitCode=$LASTEXITCODE
  $parsed=($lines -join "`n") | ConvertFrom-Json
  if($exitCode -ne 0 -or $null -ne $parsed.error){throw "ToolLab: $($parsed.error)"}
  $parsed.result
 } finally {$OutputEncoding=$oldEncoding}
}
function Get-PUToolLabCapability {
 [CmdletBinding()]
 param([Parameter(Mandatory)][string]$Workspace,[string]$Query='',[string]$Godot='',[string]$Ultra='')
 Invoke-PUToolLabRequest -Workspace $Workspace -Operation discover -Request @{query=$Query} -Godot $Godot -Ultra $Ultra
}
function Get-PUToolLabToolDetail {
 [CmdletBinding()]
 param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][string]$Name,[string]$Godot='',[string]$Ultra='')
 Invoke-PUToolLabRequest -Workspace $Workspace -Operation describe -Request @{name=$Name} -Godot $Godot -Ultra $Ultra
}
function Invoke-PUToolLabTool {
 [CmdletBinding()]
 param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][string]$Name,[hashtable]$Arguments=@{},[string]$Godot='',[string]$Ultra='')
 Invoke-PUToolLabRequest -Workspace $Workspace -Operation invoke -Request @{name=$Name;arguments=$Arguments} -Godot $Godot -Ultra $Ultra
}
Export-ModuleMember -Function Get-PUToolLabCapability,Get-PUToolLabToolDetail,Invoke-PUToolLabTool
