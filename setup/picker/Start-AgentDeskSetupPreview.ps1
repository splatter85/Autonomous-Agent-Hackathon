[CmdletBinding()]
param([Parameter(Mandatory)][string]$NativeCatalogPath,[switch]$ValidateOnly)
$ErrorActionPreference='Stop'
$hostExe=(Get-Process -Id $PID).Path
if([IO.Path]::GetFileNameWithoutExtension($hostExe) -notin 'pwsh','powershell'){throw 'Open this preview in Windows PowerShell or PowerShell 7.'}
$catalog=Join-Path ([IO.Path]::GetTempPath()) ('agent-desk-catalog-'+[guid]::NewGuid()+'.json')
$selection="$catalog.selection"
try{
 $catalogData=& "$PSScriptRoot\Build-HarnessCatalog.ps1" -InputFile $NativeCatalogPath
 $catalogData | Set-Content -LiteralPath $catalog -Encoding utf8
 $argsList=@('-NoLogo','-NoProfile','-STA','-File',"$PSScriptRoot\SuitePicker.ps1",'-CatalogPath',$catalog)
 if($ValidateOnly){$argsList+='-ValidateOnly'}
 $picked=& $hostExe @argsList
 $status=$LASTEXITCODE
 if($status -eq 2){exit 2}
 if($status -ne 0){throw "Role selection stopped (exit $status). No desk setup ran."}
 if($ValidateOnly){$picked;exit 0}
 if(!$picked){throw 'No complete selection returned. No desk setup ran.'}
 $picked | Set-Content -LiteralPath $selection -Encoding utf8
 & "$PSScriptRoot\ConvertTo-DeskRolePlans.ps1" -NativeCatalogPath $NativeCatalogPath -CatalogFile $catalog -SelectionFile $selection
}finally{Remove-Item -LiteralPath $catalog,$selection -ErrorAction SilentlyContinue}
