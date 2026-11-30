[CmdletBinding()]
param([Parameter(Mandatory)][string]$CatalogPath,[switch]$ValidateOnly,[switch]$TestControls)
$ErrorActionPreference='Stop'
$roleHelp=[ordered]@{
 worker='Processes work orders and produces the deliverable.'
 director='Helps the Worker reason through blockers and difficult cases.'
 continuity='Looks for drift or stalls and helps the Worker resume.'
 intake='Turns incoming jobs into scoped work orders.'
}
function Prop($object,[string]$key) {
 if ($null -eq $object) { return }
 foreach($property in $object.PSObject.Properties) {
  if($property.Name -ceq $key) { return $property.Value }
 }
}
$source=Get-Content -LiteralPath $CatalogPath -Raw | ConvertFrom-Json
$available=[ordered]@{}
foreach($h in @('hermes','codex')) {
 $raw=Prop (Prop $source 'harnesses') $h
 if(!$raw){continue}
 $sheet=[ordered]@{rows=[ordered]@{};tiers=[ordered]@{}}
 foreach($r in $roleHelp.Keys){
  $row=Prop (Prop $raw 'roles') $r
  $options=@(Prop $row 'options')
  if(!$options.Count){throw "No catalog options for $h/$r."}
  $byId=[Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
  $pairs=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach($option in $options){
   $id=Prop $option 'id'; $model=Prop $option 'model'; $effort=Prop $option 'effort'
   if($id -isnot [string] -or $id -cnotmatch '\A[A-Za-z0-9._:/@+-]{1,128}\z' -or
      $model -isnot [string] -or $model -cnotmatch '\A[A-Za-z0-9._:/@+-]{1,160}\z' -or
      $effort -isnot [string] -or $effort -cnotmatch '\A[a-z][a-z0-9_-]{0,23}\z'){
    throw "Invalid model option for $h/$r."
   }
   if($byId.ContainsKey($id) -or !$pairs.Add("$model $effort")){throw "Duplicate catalog ID or model/effort pair for $h/$r."}
   $byId.Add($id,[pscustomobject]@{id=$id;model=$model;effort=$effort})
  }
  $rec=Prop $row 'recommended'
  if($rec -isnot [string] -or !$byId.ContainsKey($rec)){throw "Missing or unavailable recommendation for $h/$r."}
  $reason=Prop $row 'reason'
  if($reason -isnot [string] -or $reason.Length -gt 300){$reason=''}
  $sheet.rows[$r]=@{options=$options;byId=$byId;recommended=$rec;reason=$reason}
 }
 foreach($level in @('Cheap','Regular','Expensive')){
  $preset=Prop (Prop $raw 'presets') $level
  if(!$preset){continue}
  $choices=[ordered]@{}
  foreach($r in $roleHelp.Keys){
   $id=Prop $preset $r
   if($id -isnot [string] -or !$sheet.rows[$r].byId.ContainsKey($id)){throw "Unavailable $level choice for $h/$r."}
   $choices[$r]=$id
  }
  $sheet.tiers[$level]=$choices
 }
 $available[$h]=$sheet
}
if(!$available.Count){throw 'No Hermes or Codex setup catalog was provided.'}
if($ValidateOnly){
 $v=[ordered]@{}
 foreach($h in $available.Keys){$v[$h]=@{roles=@($roleHelp.Keys);presets=@($available[$h].tiers.Keys)}}
 [Console]::Out.WriteLine((@{available=$v}|ConvertTo-Json -Depth 5 -Compress))
 return
}

Add-Type -AssemblyName System.Windows.Forms,System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form=[Windows.Forms.Form]::new()
$form.Text='Agent Desk | Setup'
$form.ClientSize=[Drawing.Size]::new(700,360)
$form.StartPosition='CenterScreen'
$form.AutoScaleMode='Dpi'
$form.FormBorderStyle='FixedDialog'
$form.MaximizeBox=$false
$form.MinimizeBox=$false
$form.Font=[Drawing.Font]::new('Segoe UI',10)
$script:updateSelection=$false
$checks=[ordered]@{}
$tabs=[Windows.Forms.TabControl]::new()
$tabs.SetBounds(16,78,668,214)
$form.Controls.Add($tabs)
$tip=[Windows.Forms.ToolTip]::new()
$tip.AutoPopDelay=20000
$tip.InitialDelay=250
$tip.ShowAlways=$true
$blocks=[ordered]@{}
function NewLabel($parent,$caption,$x,$y,$w){
 $label=[Windows.Forms.Label]::new()
 $label.Text=$caption
 $label.SetBounds($x,$y,$w,25)
 $parent.Controls.Add($label)
}
function NewCombo($parent,$name,$x,$y,$w){
 $combo=[Windows.Forms.ComboBox]::new()
 $combo.DropDownStyle='DropDownList'
 $combo.AccessibleName=$name
 $combo.SetBounds($x,$y,$w,27)
 $parent.Controls.Add($combo)
 return $combo
}
function SetEfforts($entry,[string]$preferred){
 $entry.effort.Items.Clear()
 foreach($option in $entry.data.options){
  if($option.model -ceq [string]$entry.model.SelectedItem){[void]$entry.effort.Items.Add([string]$option.effort)}
 }
 if($preferred){
  for($i=0;$i -lt $entry.effort.Items.Count;$i++){
   if($entry.effort.Items[$i] -ceq $preferred){$entry.effort.SelectedIndex=$i;return}
  }
 }
 # Unsupported prior effort requires an explicit new selection.
}
function RefreshRoleContinue($block){
 if(!$block.next){return}
 $invalid=@($block.rows.Values | Where-Object {$_.effort.SelectedIndex -lt 0})
 $block.next.Enabled=$invalid.Count -eq 0
}
function SetPair($entry,$pair){
 for($i=0;$i -lt $entry.model.Items.Count;$i++){
  if($entry.model.Items[$i] -ceq $pair.model){$entry.model.SelectedIndex=$i;break}
 }
 SetEfforts $entry $pair.effort
}
NewLabel $form 'Choose Hermes, Codex, or both. Each uses its existing harness sign-in.' 16 12 665
NewLabel $form 'Set up:' 16 45 72
$x=90
foreach($h in @('hermes','codex')){
 $title=(Get-Culture).TextInfo.ToTitleCase($h)
 $check=[Windows.Forms.CheckBox]::new()
 $check.Text=$title
 $check.SetBounds($x,42,97,24)
 $check.Enabled=$available.Contains($h)
 $check.AccessibleDescription=if(!$check.Enabled){'No supported model catalog was provided for this harness.'}else{'Include this harness in setup.'}
 $checks[$h]=$check
 $form.Controls.Add($check)
 if(!$check.Enabled){$tip.SetToolTip($check,$check.AccessibleDescription)}
 $x+=108
 if(!$check.Enabled){continue}
 $sheet=$available[$h]
 $tab=[Windows.Forms.TabPage]::new($title)
 $block=@{tab=$tab;rows=[ordered]@{};sheet=$sheet}
 $blocks[$h]=$block
 NewLabel $tab 'Preset' 13 9 117
 $preset=NewCombo $tab "$title preset" 144 6 489
 foreach($tier in $sheet.tiers.Keys){[void]$preset.Items.Add($tier)}
 [void]$preset.Items.Add('Custom')
 $preset.SelectedItem='Custom'
 $block.preset=$preset
 NewLabel $tab 'Role' 13 41 100
 NewLabel $tab 'Model' 144 41 313
 NewLabel $tab 'Thinking' 486 41 147
 $y=67
 foreach($r in $roleHelp.Keys){
  $heading=(Get-Culture).TextInfo.ToTitleCase($r)
  NewLabel $tab $heading 13 ($y+4) 96
  $info=[Windows.Forms.Button]::new()
  $info.Text=[string][char]0x24D8
  $info.AccessibleName="$title $heading role and recommendation"
  $info.SetBounds(104,$y,30,27)
  $tab.Controls.Add($info)
  $row=$sheet.rows[$r]
  $recommended=$row.byId[$row.recommended]
  $explanation="$($roleHelp[$r])$([Environment]::NewLine)Recommended: $($recommended.model) / $($recommended.effort)"
  if($row.reason){$explanation+="$([Environment]::NewLine)$($row.reason)"}
  $info.AccessibleDescription=$explanation
  $info.Tag=$explanation
  $tip.SetToolTip($info,$explanation)
  $info.Add_Click({param($sender,$eventArgs) $tip.Show([string]$sender.Tag,$sender,0,$sender.Height,12000)})
  $model=NewCombo $tab "$title $heading model" 144 $y 331
  $effort=NewCombo $tab "$title $heading thinking level" 486 $y 147
  $entry=@{model=$model;effort=$effort;data=$row;preset=$preset;block=$block}
  $model.Tag=$entry
  $effort.Tag=$entry
  $models=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach($option in $row.options){if($models.Add($option.model)){[void]$model.Items.Add([string]$option.model)}}
  SetPair $entry $recommended
  $block.rows[$r]=$entry
  $model.Add_SelectedIndexChanged({
   param($sender,$eventArgs)
   if($script:updateSelection){return}
   $script:updateSelection=$true
   try{SetEfforts $sender.Tag ([string]$sender.Tag.effort.SelectedItem);$sender.Tag.preset.SelectedItem='Custom';RefreshRoleContinue $sender.Tag.block}
   finally{$script:updateSelection=$false}
  })
  $effort.Add_SelectedIndexChanged({
   param($sender,$eventArgs)
   if(!$script:updateSelection){$sender.Tag.preset.SelectedItem='Custom';RefreshRoleContinue $sender.Tag.block}
  })
  $y+=30
 }
 $preset.Tag=$block
 $preset.Add_SelectedIndexChanged({
  param($sender,$eventArgs)
  $level=[string]$sender.SelectedItem
  $block=$sender.Tag
  if($script:updateSelection -or !$block.sheet.tiers.Contains($level)){return}
  $script:updateSelection=$true
  try{
   foreach($r in $roleHelp.Keys){
    $entry=$block.rows[$r]
    SetPair $entry $entry.data.byId[$block.sheet.tiers[$level][$r]]
   }
   RefreshRoleContinue $block
  }finally{$script:updateSelection=$false}
 })
}
$accept=[Windows.Forms.Button]::new()
$accept.Text='Continue'
$accept.SetBounds(565,314,119,30)
$accept.DialogResult=[Windows.Forms.DialogResult]::OK
$form.Controls.Add($accept)
$form.AcceptButton=$accept
$cancel=[Windows.Forms.Button]::new()
$cancel.Text='Cancel'
$cancel.SetBounds(451,314,104,30)
$cancel.DialogResult=[Windows.Forms.DialogResult]::Cancel
$form.Controls.Add($cancel)
$form.CancelButton=$cancel
NewLabel $form 'Unavailable presets are left out rather than substituted.' 16 319 430
function RefreshTabs {
 $selected=$tabs.SelectedTab
 $tabs.TabPages.Clear()
 foreach($h in $blocks.Keys){if($checks[$h].Checked){[void]$tabs.TabPages.Add($blocks[$h].tab)}}
 if($selected -and $tabs.TabPages.Contains($selected)){$tabs.SelectedTab=$selected}
 $accept.Enabled=$tabs.TabPages.Count -gt 0
}
foreach($h in $blocks.Keys){$checks[$h].Add_CheckedChanged({RefreshTabs})}
if($available.Count -eq 1){$checks[@($available.Keys)[0]].Checked=$true}else{RefreshTabs}
function ReadSelection {
 $result=[ordered]@{}
 foreach($h in $blocks.Keys){
  if(!$checks[$h].Checked){continue}
  $output=[ordered]@{}
  foreach($r in $roleHelp.Keys){
   $entry=$blocks[$h].rows[$r]
   $selected=@($entry.data.options | Where-Object {$_.model -ceq [string]$entry.model.SelectedItem -and $_.effort -ceq [string]$entry.effort.SelectedItem})
   if($selected.Count -ne 1){throw "No valid model and thinking pair selected for $h/$r."}
   $output[$r]=$entry.data.byId[[string]$selected[0].id]
  }
  $result[$h]=$output
 }
 if(!$result.Count){throw 'Select at least one harness.'}
 return @{harnesses=$result}
}

function ReadSuiteDialogs([scriptblock]$show) {
  $tabs.Visible=$false
  $form.ClientSize=[Drawing.Size]::new(700,127)
  $accept.Top=81
  $cancel.Top=81
  $form.Text='Agent Desk | Choose harnesses'
  if((& $show $form) -ne [Windows.Forms.DialogResult]::OK){return}
  foreach($h in $blocks.Keys){
   if(!$checks[$h].Checked){continue}
   $block=$blocks[$h]
   $title=$block.tab.Text
   $popup=[Windows.Forms.Form]::new()
   $popup.Text="Agent Desk | $title roles"
   $popup.ClientSize=[Drawing.Size]::new(700,290)
   $popup.StartPosition='CenterScreen'
   $popup.AutoScaleMode='Dpi'
   $popup.FormBorderStyle='FixedDialog'
   $popup.MaximizeBox=$false
   $popup.MinimizeBox=$false
   $popup.Font=$form.Font
   $panel=$null
   try{
    NewLabel $popup 'Choose a supported model and thinking level for each ETHOS role.' 16 12 665
    $panel=[Windows.Forms.Panel]::new()
    $panel.SetBounds(16,40,668,192)
    $popup.Controls.Add($panel)
    foreach($control in @($block.tab.Controls | ForEach-Object {$_})){$panel.Controls.Add($control)}
    NewLabel $popup 'Unavailable presets are not substituted.' 16 252 430
    $next=[Windows.Forms.Button]::new()
    $next.Text='Continue'
    $next.SetBounds(565,247,119,30)
    $next.DialogResult=[Windows.Forms.DialogResult]::OK
    $popup.Controls.Add($next)
    $popup.AcceptButton=$next
    $block.next=$next
    RefreshRoleContinue $block
    $back=[Windows.Forms.Button]::new()
    $back.Text='Cancel'
    $back.SetBounds(451,247,104,30)
    $back.DialogResult=[Windows.Forms.DialogResult]::Cancel
    $popup.Controls.Add($back)
    $popup.CancelButton=$back
    if((& $show $popup) -ne [Windows.Forms.DialogResult]::OK){return}
   }finally{
    if($panel){foreach($control in @($panel.Controls | ForEach-Object {$_})){$block.tab.Controls.Add($control)}}
    $block.next=$null
    $popup.Dispose()
   }
  }
  ReadSelection
}

try{
 if($TestControls){
  if($available.Count -eq 2 -and $accept.Enabled){throw 'Both-harness setup must start with no automatic selection.'}
  foreach($h in $blocks.Keys){$checks[$h].Checked=$true}
  $output=ReadSelection
  if($output.harnesses.Count -ne $available.Count){throw 'Combined output omitted a checked harness.'}
  foreach($h in $blocks.Keys){
   $block=$blocks[$h]
   foreach($level in $block.sheet.tiers.Keys){
    $block.preset.SelectedItem=$level
    $output=ReadSelection
    foreach($r in $roleHelp.Keys){
     if($output.harnesses[$h][$r].id -cne $block.sheet.tiers[$level][$r]){throw "Preset UI mismatch: $h/$level/$r"}
    }
   }
   $entry=$block.rows['worker']
   if($entry.model.Items.Count -gt 1){
    $oldEffort=[string]$entry.effort.SelectedItem
    $entry.model.SelectedIndex=($entry.model.SelectedIndex+1)%$entry.model.Items.Count
    if($oldEffort -cnotin @($entry.effort.Items) -and $entry.effort.SelectedIndex -ne -1){throw 'An unsupported effort was silently replaced.'}
    if($block.preset.SelectedItem -cne 'Custom'){throw 'Manual model selection did not switch to Custom.'}
    foreach($item in $entry.effort.Items){
     if(!($entry.data.options|Where-Object {$_.model -ceq $entry.model.SelectedItem -and $_.effort -ceq $item})){throw 'An unsupported model/effort pair was displayed.'}
    }
   }
   $checks[$h].Checked=$false
   if($checks[$h].Checked -or $tabs.TabPages.Contains($block.tab)){throw 'Unchecking harness did not remove tab.'}
   if($tabs.TabPages.Count -gt 0){$output=ReadSelection;if($output.harnesses.Contains($h)){throw 'Unchecked harness still appears in output.'}}
  }
  if($accept.Enabled){throw 'Continue is enabled with no selection.'}
  foreach($h in $blocks.Keys){
   $checks[$h].Checked=$true
   foreach($r in $roleHelp.Keys){
    $entry=$blocks[$h].rows[$r]
    $script:updateSelection=$true
    try{SetPair $entry $entry.data.byId[$entry.data.recommended]}finally{$script:updateSelection=$false}
   }
  }
  $observed=[Collections.Generic.List[string]]::new()
  $confirmed=ReadSuiteDialogs {param($dialog) $observed.Add($dialog.Text); [Windows.Forms.DialogResult]::OK}
  $expected=@('Agent Desk | Choose harnesses')+@($blocks.Keys|ForEach-Object {"Agent Desk | $((Get-Culture).TextInfo.ToTitleCase($_)) roles"})
  if(($observed -join '|') -cne ($expected -join '|') -or $confirmed.harnesses.Count -ne $blocks.Count){throw 'Harness popups or result did not match selected order.'}
  $observed.Clear()
  $cancelled=ReadSuiteDialogs {
   param($dialog)
   $observed.Add($dialog.Text)
   if($observed.Count -eq $expected.Count){[Windows.Forms.DialogResult]::Cancel}else{[Windows.Forms.DialogResult]::OK}
  }
  if($null -ne $cancelled -or ($observed -join '|') -cne ($expected -join '|')){throw 'Last popup cancellation leaked a partial selection.'}
  [Console]::Out.WriteLine('Control and dialog sequence tests passed; UI was not shown.')
 }else{
  $choice=ReadSuiteDialogs {param($dialog) $dialog.ShowDialog()}
  if(!$choice){exit 2}
  [Console]::Out.WriteLine(($choice|ConvertTo-Json -Depth 7 -Compress))
 }
}finally{$form.Dispose();$tip.Dispose()}
