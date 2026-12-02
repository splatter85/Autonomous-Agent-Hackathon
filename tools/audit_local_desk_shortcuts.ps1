# Read-only check for the four legacy Windows desktop shortcuts in the guided post-contest lane.
# No launcher, desktop window, provider, model, installed desk or signed control is started/opened.
[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)][string]$Package,
  [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{40}$')][string]$ExpectedCommit,
  [string]$DesktopFolder=[Environment]::GetFolderPath('Desktop')
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$pkg=(Get-Item -LiteralPath $Package).FullName.TrimEnd('\')
$release=Get-Content -LiteralPath (Join-Path $pkg 'contest-release.json') -Raw | ConvertFrom-Json
$viewer=Join-Path $pkg 'visualizer'
$manifest=Join-Path $viewer 'viewer-release.json'
if($release.distribution -ne 'post-submission-guided' -or $release.sourceCommit -ne $ExpectedCommit -or
   (Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $release.viewerManifestSha256 -or
   (Get-Content -LiteralPath $manifest -Raw|ConvertFrom-Json).sourceCommit -ne $ExpectedCommit){
  throw 'Package and Viewer must agree with the independently selected post-submission revision.'
}
$spec=@(
  @{name='Agent Desk';script='setup\launch.py';icon='desk-launch.ico';stop=$false;demo=$false},
  @{name='Stop Agent Desk';script='setup\launch.py';icon='desk-stop.ico';stop=$true;demo=$false},
  @{name='SIM';script='tools\standalone_sim.py';icon='desk.ico';stop=$false;demo=$true},
  @{name='Studio';script='tools\standalone_sim.py';icon='desk.ico';stop=$false;demo=$false}
)
$ws=New-Object -ComObject WScript.Shell
foreach($row in $spec){
  $lnk=Join-Path $DesktopFolder ($row.name+'.lnk')
  if(!(Test-Path -LiteralPath $lnk -PathType Leaf)){throw "Missing shortcut: $($row.name)"}
  $link=$ws.CreateShortcut($lnk)
  $script=Join-Path $pkg $row.script
  $icon=Join-Path (Join-Path $pkg 'tools') $row.icon
  if(!(Test-Path -LiteralPath $script -PathType Leaf) -or !(Test-Path -LiteralPath $icon -PathType Leaf)){
    throw "Missing installed entry point or icon: $($row.name)"
  }
  $file=$release.files.PSObject.Properties[$row.script.Replace('\','/')].Value
  if((Get-FileHash -LiteralPath $script -Algorithm SHA256).Hash -ne $file.sha256){
    throw "Installed entry point differs from release manifest: $($row.name)"
  }
  $argsText=$link.Arguments
  $callPattern='^(?:(?:-I|-B)\s+)*"'+[regex]::Escape($script)+'"(?=\s|$)'
  $viewPattern='(?:^|\s)--viewer\s+"'+[regex]::Escape($viewer)+'"(?=\s|$)'
  if($link.WorkingDirectory -ne $pkg -or $link.IconLocation -ne ($icon+',0') -or
     (Split-Path -Leaf $link.TargetPath) -ne 'pythonw.exe' -or !(Test-Path -LiteralPath $link.TargetPath -PathType Leaf) -or
     $argsText -notmatch $callPattern -or $argsText -notmatch $viewPattern -or
     [regex]::Matches($argsText,'(?:^|\s)--viewer(?:-current)?(?=\s|$)').Count -ne 1 -or
     ($argsText -match '(?:^|\s)--demo(?=\s|$)') -ne $row.demo -or
     ($argsText -match '(?:^|\s)--stop(?=\s|$)') -ne $row.stop){
    throw "Shortcut targets a different build, mode, or icon: $($row.name)"
  }
}
[pscustomobject]@{status='verified';commit=$ExpectedCommit;shortcuts=@($spec|ForEach-Object {$_.name});scope='launch metadata only; no desk or job started'}|ConvertTo-Json -Compress
