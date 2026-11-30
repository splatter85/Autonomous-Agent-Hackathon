[CmdletBinding()]
param([Parameter(Mandatory)][string]$NativeCatalogPath,[Parameter(Mandatory)][string]$CatalogFile,[Parameter(Mandatory)][string]$SelectionFile)
$ErrorActionPreference='Stop'
$selected=& "$PSScriptRoot\Resolve-HarnessSelection.ps1" -CatalogFile $CatalogFile -SelectionFile $SelectionFile|ConvertFrom-Json
$native=Get-Content -LiteralPath $NativeCatalogPath -Raw|ConvertFrom-Json
$plans=[ordered]@{}
if($selected.harnesses.hermes){
 $provider=[string]$native.harnesses.hermes.provider
 if($provider -cnotmatch '\A[a-z0-9][a-z0-9_-]{0,63}\z'){throw 'No native authenticated Hermes provider was supplied. Neither setup will start.'}
 $roles=[ordered]@{}
 foreach($p in $selected.harnesses.hermes.PSObject.Properties){
  $roles[$p.Name]=@{model=$p.Value.model;provider=$provider;reasoning=$p.Value.effort}
 }
 $plans.hermes=@{schema='agent-desk.hermes-role-plan.v1';roles=$roles}
}
if($selected.harnesses.codex){$plans.codex=$selected.harnesses.codex}
@{plans=$plans}|ConvertTo-Json -Depth 12
