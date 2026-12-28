[CmdletBinding()]
param(
 [string]$Workspace=(Join-Path $PSScriptRoot 'demo'),
 [string]$Godot='',
 [string]$Ultra='',
 [int]$Port=8765,
 [switch]$NoBrowser
)
$ErrorActionPreference='Stop'
$python=Get-Command python -ErrorAction SilentlyContinue
if(-not $python){$python=Get-Command python3 -ErrorAction SilentlyContinue}
if(-not $python){throw 'Python 3.9+ is required.'}
$arguments=@((Join-Path $PSScriptRoot 'native/server.py'),'--workspace',$Workspace,'--port',"$Port")
if($Godot){$arguments+=@('--godot',$Godot)}
if($Ultra){$arguments+=@('--ultra',$Ultra)}
if($NoBrowser){$arguments+='--no-browser'}
& $python.Source @arguments
exit $LASTEXITCODE
