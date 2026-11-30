param([Parameter(Mandatory)][string]$CatalogPath,[switch]$ValidateOnly)
$ErrorActionPreference='Stop'
$roles=[ordered]@{
  worker='Does the work: compares the shipment, writes the report, and checks it.'
  director='Helps the Worker reason through tricky cases and blockers.'
  continuity='Watches for stalls and helps work resume.'
  intake='Reads incoming jobs and turns them into scoped work orders.'
}
$catalog=Get-Content -LiteralPath $CatalogPath -Raw | ConvertFrom-Json
$labels=@{}
foreach($role in $roles.Keys){
 $row=$catalog.roles.PSObject.Properties[$role].Value
 if(!$row -or @($row.options).Count -eq 0){throw "No harness model is available for $role."}
 $seen=@{}
 $labels[$role]=@(
  foreach($o in $row.options){
   $id=[string]$o.id; $model=[string]$o.model; $effort=[string]$o.effort
   if($id -cnotmatch '\A[A-Za-z0-9._:/@+-]{1,128}\z' -or $model -cnotmatch '\A[A-Za-z0-9._:/@+-]{1,160}\z' -or $effort -cnotmatch '\A[a-z][a-z0-9_-]{0,23}\z' -or $seen.ContainsKey($id)){throw "Invalid harness catalog for $role."}
   $seen[$id]=$true
   $badge=if($id -ceq $row.recommended){' (recommended)'}else{''}
   [pscustomobject]@{id=$id;label="$model / $effort$badge"}
  }
 )
 if(!$seen.ContainsKey([string]$row.recommended)){throw "Recommended choice is not available for $role."}
}
$presets=[ordered]@{}
if($catalog.PSObject.Properties['presets']){
 foreach($tier in 'Cheap','Regular','Expensive'){
  $entry=$catalog.presets.PSObject.Properties[$tier].Value
  if(!$entry){continue}
  foreach($role in $roles.Keys){
   $choice=[string]$entry.PSObject.Properties[$role].Value
   if(!$choice -or $choice -cnotin $labels[$role].id){throw "Preset '$tier' includes an unavailable choice for $role."}
  }
  $presets[$tier]=$entry
 }
}
if($ValidateOnly){[Console]::Out.WriteLine((@{available=$true;roles=@($roles.Keys);presets=@($presets.Keys)}|ConvertTo-Json -Compress));exit 0}
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='Agent Desk | Choose ETHOS models'
$form.StartPosition='CenterScreen'
$form.ClientSize=New-Object Drawing.Size(605,375)
$form.AutoScaleMode='Dpi'
$form.FormBorderStyle='FixedDialog'
$form.MaximizeBox=$false
$form.MinimizeBox=$false
$form.Font=New-Object Drawing.Font('Segoe UI',10)
function Label($text,$x,$y,$w,$h){
 $n=New-Object Windows.Forms.Label
 $n.Text=$text; $n.SetBounds($x,$y,$w,$h)
 [void]$form.Controls.Add($n)
}
Label 'Choose an ETHOS setup. The installer creates the four roles.' 18 16 565 28
Label 'The model list comes from your harness. No key is requested.' 18 46 565 26
Label 'Preset' 18 82 86 27
$preset=New-Object Windows.Forms.ComboBox
$preset.DropDownStyle='DropDownList'; $preset.SetBounds(120,79,462,30)
foreach($tier in $presets.Keys){[void]$preset.Items.Add($tier)}
[void]$preset.Items.Add('Custom')
$preset.SelectedItem='Custom'
if($presets.Count -eq 0){$preset.Enabled=$false}
[void]$form.Controls.Add($preset)
$tip=New-Object Windows.Forms.ToolTip
$tip.AutoPopDelay=18000; $tip.InitialDelay=220
$pickers=@{}; $y=122
foreach($role in $roles.Keys){
 $heading=$role.Substring(0,1).ToUpperInvariant()+$role.Substring(1)
 Label $heading 18 $y 105 29
 $info=New-Object Windows.Forms.Button
 $info.Text=[string][char]0x24D8
 $info.AccessibleName="$heading role and recommended model"
 $info.SetBounds(120,$y,33,28)
 $row=$catalog.roles.PSObject.Properties[$role].Value
 $rec=$row.options | Where-Object id -CEQ $row.recommended | Select-Object -First 1
 $infoText="$($roles[$role])$([Environment]::NewLine)Recommended: $($rec.model) / $($rec.effort)"
 $info.Tag=$infoText; $tip.SetToolTip($info,$infoText)
 $info.Add_Click({param($sender,$eventArgs) $tip.Show([string]$sender.Tag,$sender,0,$sender.Height,12000)})
 [void]$form.Controls.Add($info)
 $combo=New-Object Windows.Forms.ComboBox
 $combo.DropDownStyle='DropDownList'; $combo.SetBounds(164,$y,418,28)
 foreach($entry in $labels[$role]){[void]$combo.Items.Add($entry.label)}
 $row=$catalog.roles.PSObject.Properties[$role].Value
 for($i=0;$i -lt $labels[$role].Count;$i++){if($labels[$role][$i].id -ceq $row.recommended){$combo.SelectedIndex=$i;break}}
 [void]$form.Controls.Add($combo)
 $pickers[$role]=$combo; $y+=47
}
$script:applyingPreset=$false
foreach($role in $roles.Keys){
 $pickers[$role].Add_SelectedIndexChanged({if(!$script:applyingPreset){$preset.SelectedItem='Custom'}})
}
$preset.Add_SelectedIndexChanged({
 $tier=[string]$preset.SelectedItem
 if(!$presets.Contains($tier)){return}
 $script:applyingPreset=$true
 try{
  foreach($r in $roles.Keys){
   $wanted=[string]$presets[$tier].PSObject.Properties[$r].Value
   for($i=0;$i -lt $labels[$r].Count;$i++){
    if($labels[$r][$i].id -ceq $wanted){$pickers[$r].SelectedIndex=$i;break}
   }
  }
 }finally{$script:applyingPreset=$false}
})
if($presets.Contains('Regular')){$preset.SelectedItem='Regular'}
$go=New-Object Windows.Forms.Button
$go.Text='Continue setup'; $go.DialogResult='OK'; $go.SetBounds(430,321,152,34)
$cancel=New-Object Windows.Forms.Button
$cancel.Text='Cancel'; $cancel.DialogResult='Cancel'; $cancel.SetBounds(326,321,96,34)
[void]$form.Controls.Add($go); [void]$form.Controls.Add($cancel)
$form.AcceptButton=$go; $form.CancelButton=$cancel
try{
 if($form.ShowDialog() -ne [Windows.Forms.DialogResult]::OK){exit 2}
 $selected=[ordered]@{}
 foreach($role in $roles.Keys){$selected[$role]=$labels[$role][$pickers[$role].SelectedIndex].id}
 [Console]::Out.WriteLine(($selected|ConvertTo-Json -Compress))
}finally{$tip.Dispose();$form.Dispose()}