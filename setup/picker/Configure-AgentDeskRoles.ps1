[CmdletBinding()]
param([string]$NativeCatalogPath, [string]$OutputDirectory=(Join-Path $env:LOCALAPPDATA 'AgentDesk\RolePlans'),
      [switch]$ValidateOnly)
$ErrorActionPreference='Stop'
if(!$NativeCatalogPath){
 if($ValidateOnly){throw 'Pass the path to a secret-free native model catalog for validation.'}
 Add-Type -AssemblyName System.Windows.Forms
 $dialog=[Windows.Forms.OpenFileDialog]::new()
 try{
  $dialog.Title='Open an Agent Desk model catalog (no keys or account data)'
  $dialog.Filter='Model catalog (*.json)|*.json'
  if($dialog.ShowDialog() -ne [Windows.Forms.DialogResult]::OK){Write-Host 'Cancelled. Nothing was saved or installed.';exit 2}
  $NativeCatalogPath=$dialog.FileName
 }finally{$dialog.Dispose()}
}
$catalog=Get-Item -LiteralPath $NativeCatalogPath
if($catalog.PSIsContainer -or $catalog.Length -gt 262144 -or ($catalog.Attributes -band [IO.FileAttributes]::ReparsePoint)){
 throw 'Choose a regular JSON model catalog no larger than 256 KiB.'
}
$hostExe=(Get-Process -Id $PID).Path
$arguments=@('-NoLogo','-NoProfile','-STA','-File',"$PSScriptRoot\Start-AgentDeskSetupPreview.ps1",'-NativeCatalogPath',$catalog.FullName)
if($ValidateOnly){$arguments+='-ValidateOnly'}
$result=& $hostExe @arguments
$code=$LASTEXITCODE
if($code -eq 2){Write-Host 'Cancelled. Nothing was saved or installed.';exit 2}
if($code -ne 0){throw "Model selection did not finish (exit $code). Nothing was installed."}
if($ValidateOnly){$result;exit 0}
if(!$result){throw 'No complete selection returned. Nothing was saved or installed.'}
$files=& "$PSScriptRoot\Save-RolePlans.ps1" -PlansJson ($result -join [Environment]::NewLine) -OutputDirectory $OutputDirectory | ConvertFrom-Json
Write-Host ''
Write-Host 'Model choices saved. No harness, desk, or email sandbox was started.'
if($files.hermes){
 $root=Split-Path (Split-Path $PSScriptRoot)
 $entry=Join-Path $root 'Start Agent Desk (Hermes).cmd'
 Write-Host "Hermes selection: $($files.hermes)"
 Write-Host "To enroll in your signed-in Hermes, paste this line into Command Prompt:"
 Write-Host ('"{0}" --role-plan "{1}"' -f $entry,$files.hermes)
}
if($files.codex){
 Write-Host "Codex configuration handoff: $($files.codex)"
 Write-Host 'Do not treat this file as a Codex installation. Use it only with a separately qualified Codex installer that accepts per-role routes.'
}
