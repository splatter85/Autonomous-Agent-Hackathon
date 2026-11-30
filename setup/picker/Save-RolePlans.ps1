[CmdletBinding()]
param([Parameter(Mandatory)][string]$PlansJson,[Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
$selected=ConvertFrom-Json -InputObject $PlansJson
if(!$selected.plans){throw 'Missing verified harness routes.'}
$jobs=[ordered]@{}
$roles='worker','director','continuity','intake'
$knownEfforts='none','minimal','low','medium','high','xhigh','max','ultra'
function RequireFields($value,$expected){
 if(!$value -or @(Compare-Object @($value.PSObject.Properties.Name | Sort-Object) @($expected | Sort-Object) -CaseSensitive).Count){
  throw 'Unexpected or missing field in role configuration.'
 }
}
$requests=@($selected.plans.PSObject.Properties.Name)
if(@($requests | Where-Object {$_ -cnotin 'hermes','codex'}).Count){throw 'Unknown harness requested.'}
foreach($h in 'hermes','codex'){
 $choice=$selected.plans.PSObject.Properties[$h]
 if(!$choice){continue}
 $plan=$choice.Value
 if($h -eq 'hermes'){
  RequireFields $plan ('schema','roles')
  if($plan.schema -cne 'agent-desk.hermes-role-plan.v1'){throw 'Incorrect Hermes role-plan schema.'}
  $rows=$plan.roles
 }else{$rows=$plan}
 RequireFields $rows $roles
 $canonical=[ordered]@{}
 foreach($role in $roles){
  $row=$rows.$role
  if($h -eq 'hermes'){
   RequireFields $row ('provider','model','reasoning')
   if([string]$row.provider -cnotmatch '\A[a-z0-9][a-z0-9_-]{0,63}\z'){throw 'Invalid Hermes provider spelling.'}
   $canonical[$role]=[ordered]@{provider=[string]$row.provider;model=[string]$row.model;reasoning=[string]$row.reasoning}
   $effort=$row.reasoning
  }else{
   RequireFields $row ('model','effort')
   $canonical[$role]=[ordered]@{model=[string]$row.model;effort=[string]$row.effort}
   $effort=$row.effort
  }
  if([string]$row.model -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,199}\z' -or [string]$effort -cnotin $knownEfforts){
   throw "Invalid model or thinking setting for $h $role. Refresh the native catalog."
  }
 }
 if($h -eq 'hermes'){$canonical=[ordered]@{schema=$plan.schema;roles=$canonical}}
 $jobs[$h]=$canonical | ConvertTo-Json -Depth 12
}
if(!$jobs.Count){throw 'No verified harness routes were returned; nothing was installed.'}
$root=[IO.Path]::GetFullPath($OutputDirectory)
# Publish the complete suite together. If the choices were already saved, reuse their exact bytes.
$utf8=[Text.UTF8Encoding]::new($false)
$sha=[Security.Cryptography.SHA256]::Create()
try {$id=([BitConverter]::ToString($sha.ComputeHash($utf8.GetBytes(($jobs | ConvertTo-Json -Compress))))).Replace('-','').ToLowerInvariant()} finally {$sha.Dispose()}
$dest=Join-Path $root "role-plans-$id"
$null=[IO.Directory]::CreateDirectory($root)
if(!(Test-Path -LiteralPath $dest)){
 $scratch=Join-Path $root ('.role-plan-write-'+[guid]::NewGuid())
 $null=[IO.Directory]::CreateDirectory($scratch)
 try{
  foreach($h in $jobs.Keys){[IO.File]::WriteAllText((Join-Path $scratch "$h.json"),$jobs[$h]+[Environment]::NewLine,$utf8)}
  try{[IO.Directory]::Move($scratch,$dest)}catch [IO.IOException]{if(!(Test-Path -LiteralPath $dest -PathType Container)){throw}}
 }finally{
  # Only clean up this operation's own fixed filenames, never recurse over a computed path.
  foreach($h in $jobs.Keys){Remove-Item -LiteralPath (Join-Path $scratch "$h.json") -ErrorAction SilentlyContinue}
  if(Test-Path -LiteralPath $scratch -PathType Container){[IO.Directory]::Delete($scratch)}
 }
}
foreach($h in $jobs.Keys){
 $file=Join-Path $dest "$h.json"
 $item=Get-Item -LiteralPath $file
 if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    [IO.File]::ReadAllText($file,$utf8) -cne ($jobs[$h]+[Environment]::NewLine)){
  throw 'Existing saved choices do not match this configuration; nothing was overwritten.'
 }
}
$result=[ordered]@{}
foreach($h in $jobs.Keys){$result[$h]=Join-Path $dest "$h.json"}
$result|ConvertTo-Json
