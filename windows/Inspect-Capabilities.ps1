# Read-only probe. Searches no company files or DSNs. Performs no UI actions.
[CmdletBinding()]
param(
    [ValidateSet("Drivers","Controls")][string]$Mode="Drivers",
    [int]$TargetProcessId=0
)
$ErrorActionPreference="Stop"
if ($Mode -eq "Drivers") {
    if (-not (Get-Command Get-OdbcDriver -ErrorAction SilentlyContinue)) {
        throw "This Windows installation does not expose Get-OdbcDriver. Ask your administrator; do not install a driver based on this result."
    }
    $drivers = @(Get-OdbcDriver | Where-Object { $_.Name -match 'ABSS|MYOB' } | Select-Object Name,Platform)
    [pscustomobject]@{mode="registry driver inventory only";matches=$drivers;entitlement="unknown; confirm with your provider";connected=$false} | ConvertTo-Json -Depth 4
    exit
}
if ($TargetProcessId -le 0) { throw "Specify the PID of the ABSS window you opened (Task Manager > Details). No process is selected automatically." }
$p=Get-Process -Id $TargetProcessId
if ($p.MainWindowHandle -eq 0) {throw "Selected process has no main window."}
$version=$p.MainModule.FileVersionInfo
if (("$($version.ProductName) $($version.CompanyName) $($p.ProcessName)") -notmatch 'ABSS|MYOB') {throw "Selected process is not identified as ABSS/MYOB. No window inspected."}
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[System.Windows.Automation.AutomationElement]::FromHandle($p.MainWindowHandle)
if ($root.Current.ProcessId -ne $TargetProcessId){throw "Window PID changed."}
$walker=[System.Windows.Automation.TreeWalker]::ControlViewWalker
$stack=New-Object 'System.Collections.Generic.Stack[System.Object]'
$stack.Push($root)
$types=@{}; $count=0; $legacy=0; $timer=[Diagnostics.Stopwatch]::StartNew()
while ($stack.Count -gt 0 -and $count -lt 256 -and $timer.ElapsedMilliseconds -lt 5000) {
    $node=$stack.Pop()
    if ($node.Current.ProcessId -ne $TargetProcessId) {continue}
    $count++;$key=$node.Current.ControlType.ProgrammaticName
    $types[$key]=1+[int]$types[$key]
    $pattern=$null
    if ($node.TryGetCurrentPattern([System.Windows.Automation.LegacyIAccessiblePattern]::Pattern,[ref]$pattern)) {$legacy++}
    $child=$walker.GetFirstChild($node)
    while ($null -ne $child -and ($stack.Count+$count) -lt 256 -and $timer.ElapsedMilliseconds -lt 5000) {
        if ($child.Current.ProcessId -eq $TargetProcessId){$stack.Push($child)}
        $child=$walker.GetNextSibling($child)
    }
}
[pscustomobject]@{mode="read-only UIA sample";product=$version.ProductName;build=$version.FileVersion;sampled=$count;types=$types;legacyPatternCount=$legacy;note="No names, values, text, handles, database reads or actions recorded. Counts do not prove workflow support."} | ConvertTo-Json -Depth 4
