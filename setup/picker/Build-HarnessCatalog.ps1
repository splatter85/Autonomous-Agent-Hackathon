[CmdletBinding()]
param([Parameter(Mandatory)][string]$InputFile)
$ErrorActionPreference='Stop'
$src=Get-Content -LiteralPath $InputFile -Raw | ConvertFrom-Json
$keys='worker','director','continuity','intake'
$matrix=[ordered]@{
  Cheap=@{worker='cheap/medium';director='cheap/medium';continuity='cheap/medium';intake='cheap/medium'}
  Regular=@{worker='regular/medium';director='strong/medium';continuity='cheap/medium';intake='regular/medium'}
  Expensive=@{worker='strong/medium';director='strong/xhigh';continuity='cheap/xhigh';intake='strong/medium'}
}
$catalog=[ordered]@{harnesses=[ordered]@{};unavailable=[ordered]@{}}
foreach($h in 'Hermes','Codex') {
 $entry=$src.harnesses.PSObject.Properties[$h].Value
 if(!$entry){continue}
 $options=@()
 $seen=@{}
 foreach($m in @($entry.models)){
  if([string]$m.id -cnotmatch '\A[A-Za-z0-9._:/@+-]{1,100}\z' -or $seen.ContainsKey([string]$m.id)){throw "Invalid or duplicate $h model."}
  $seen[[string]$m.id]=$true
  foreach($e in @($m.efforts|Select-Object -Unique)){
   if([string]$e -cnotmatch '\A[a-z][a-z0-9_-]{0,23}\z'){throw "Invalid $h effort."}
   $options+=@{id="$($m.id)@$e";model=[string]$m.id;effort=[string]$e}
  }
 }
 if(!$options.Count){throw "No usable $h models found."}
 $roles=[ordered]@{}; $presets=[ordered]@{}; $missing=[ordered]@{}
 foreach($tier in $matrix.Keys){
  $p=[ordered]@{}; $gaps=@()
  foreach($role in $keys){
   $alias,$effort=$matrix[$tier][$role].Split('/')
   $mapping=$entry.aliases.PSObject.Properties[$alias]
   $model=if($mapping){[string]$mapping.Value}else{''}
   $id="$model@$effort"
   if(!$model -or $id -cnotin $options.id){$gaps+= "$role needs $alias / $effort"}else{$p[$role]=$id}
  }
  if($gaps.Count){$missing[$tier]=$gaps}else{$presets[$tier]=$p}
 }
 foreach($role in $keys){
  $rec=if($presets.Contains('Regular')){$presets['Regular'][$role]}else{"$($entry.default.model)@$($entry.default.effort)"}
  if($rec -cnotin $options.id){throw "No verified fallback for $h $role. Refresh the harness catalog."}
  $roles[$role]=@{recommended=$rec;options=$options}
 }
 $catalog.harnesses[$h.ToLowerInvariant()]=@{roles=$roles;presets=$presets}
 $catalog.unavailable[$h.ToLowerInvariant()]=$missing
}
if(!$catalog.harnesses.Count){throw 'No supported signed-in harness catalog.'}
$catalog | ConvertTo-Json -Depth 12
