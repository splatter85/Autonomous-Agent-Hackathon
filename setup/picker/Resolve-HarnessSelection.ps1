[CmdletBinding()]
param([Parameter(Mandatory)][string]$CatalogFile,[Parameter(Mandatory)][string]$SelectionFile)
$ErrorActionPreference='Stop'
$catalog=Get-Content -LiteralPath $CatalogFile -Raw|ConvertFrom-Json
$selection=Get-Content -LiteralPath $SelectionFile -Raw|ConvertFrom-Json
$roles='worker','director','continuity','intake'
$selected=@($selection.harnesses.PSObject.Properties)
if(!$selected.Count -or $selected.Count -gt 2){throw 'Select Hermes, Codex, or both.'}
$out=[ordered]@{}
foreach($h in $selected){
 if($h.Name -cnotin 'hermes','codex'){throw 'Unknown selected harness.'}
 $available=$catalog.harnesses.PSObject.Properties[$h.Name].Value
 if(!$available){throw "No verified catalog for $($h.Name)."}
 $actual=@($h.Value.PSObject.Properties.Name)
 if($actual.Count -ne 4 -or @($roles|Where-Object {$_ -cnotin $actual}).Count){throw 'All four exact role names are required.'}
 $resolved=[ordered]@{}
 foreach($role in $roles){
  $choice=$h.Value.PSObject.Properties[$role].Value
  $options=@($available.roles.PSObject.Properties[$role].Value.options|Where-Object { $_.id -ceq $choice.id })
  if($options.Count -ne 1 -or $choice.model -cne $options[0].model -or $choice.effort -cne $options[0].effort){throw "Selection for $($h.Name)/$role is stale or invalid."}
  $resolved[$role]=@{model=$options[0].model;effort=$options[0].effort}
 }
 $out[$h.Name]=$resolved
}
@{harnesses=$out}|ConvertTo-Json -Depth 10
