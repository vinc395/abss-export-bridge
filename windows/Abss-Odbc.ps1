# Talks to ABSS through its own ODBC Direct driver. The driver is 32-bit, so bridge/abss.py runs
# this file with the 32-bit PowerShell built into Windows. One JSON request arrives on stdin; one
# marked JSON line goes to stdout. The marker matters: the driver prints its own diagnostics there.
# Approval, version checks and duplicate checks live in bridge/abss.py. Do not run this by hand.
$ErrorActionPreference = 'Stop'
$Marker = '@@ABSS-BRIDGE@@'

function Send-Reply($value) {
    $json = ConvertTo-Json -InputObject $value -Depth 8 -Compress
    $json = [regex]::Replace($json, '[^\x20-\x7e]', { param($m) '\u{0:x4}' -f [int][char]$m.Value })
    [Console]::Out.WriteLine(); [Console]::Out.WriteLine($Marker + $json); [Console]::Out.Flush()
}
function Get-FileSha256($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Get-RunningAbss { @(Get-Process -Name ABSSAcct, ABSSPrem -ErrorAction SilentlyContinue | ForEach-Object { $_.Id }) }

function Find-Abss {
    $programs = @(); $seen = @{}
    foreach ($view in 'Registry32', 'Registry64') {
        $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine', $view)
        $root = $base.OpenSubKey('SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall')
        if (-not $root) { continue }
        foreach ($name in $root.GetSubKeyNames()) {
            $key = $root.OpenSubKey($name); if (-not $key) { continue }
            $title = [string]$key.GetValue('DisplayName'); $folder = [string]$key.GetValue('InstallLocation')
            if ($title -notmatch '^ABSS (Accounting|Premier)' -or -not $folder -or $seen[$folder]) { continue }
            foreach ($file in 'ABSSAcct.exe', 'ABSSPrem.exe') {
                $exe = Join-Path $folder $file
                if (-not (Test-Path -LiteralPath $exe)) { continue }
                $seen[$folder] = $true
                $sample = Join-Path $folder 'Clearwtr.MYO'
                $programs += @{
                    title = $title; version = [string]$key.GetValue('DisplayVersion'); exe = $exe
                    file_version = (Get-Item -LiteralPath $exe).VersionInfo.FileVersion; exe_sha256 = Get-FileSha256 $exe
                    sample = $(if (Test-Path -LiteralPath $sample) { $sample } else { '' })
                }
            }
        }
    }
    $drivers = @()
    $odbc = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine', 'Registry32').OpenSubKey('SOFTWARE\ODBC\ODBCINST.INI')
    if ($odbc) {
        foreach ($name in $odbc.GetSubKeyNames()) {
            if ($name -notmatch '^ABSS[A-Z]+\d+$') { continue }
            $dll = [string]$odbc.OpenSubKey($name).GetValue('Driver')
            if (Test-Path -LiteralPath $dll) { $drivers += @{ name = $name; dll_sha256 = Get-FileSha256 $dll } }
        }
    }
    @{ programs = @($programs); drivers = @($drivers); running = @(Get-RunningAbss); short_date = (Get-Culture).DateTimeFormat.ShortDatePattern }
}

function Open-Company($r, [bool]$write) {
    foreach ($v in $r.driver, $r.database, $r.user, $r.password, $r.exe, $r.key) {
        if ([string]$v -match '[;{}\x00-\x1f]') { throw 'A path, user name or password contains a character the ABSS driver cannot accept: ; { or }' }
    }
    $last = $null
    # The 20.3.2 manual says TYPE=ABSS, but that driver only accepts MYOB. Try both in case a later one changes.
    foreach ($type in 'MYOB', 'ABSS') {
        $cs = "Driver={$($r.driver)};TYPE=$type;UID=$($r.user);PWD=$($r.password);DATABASE=$($r.database);NETWORK_PROTOCOL=NONET;DRIVER_COMPLETION=DRIVER_NOPROMPT;"
        if ($write) {
            $cs += "ACCESS_TYPE=READ_WRITE;HOST_EXE_PATH=$($r.exe);"
            if ($r.key) { $cs += "KEY=$($r.key);" }
        } else { $cs += 'ACCESS_TYPE=READ;' }
        $c = New-Object System.Data.Odbc.OdbcConnection $cs
        $c.ConnectionTimeout = $(if ($write) { 90 } else { 20 })
        try { $c.Open(); return $c }
        catch { $last = $_; $c.Dispose(); if ("$_" -notmatch 'database type') { throw } }
    }
    throw $last
}
function Read-Rows($c, [string]$sql) {
    $m = $c.CreateCommand(); $m.CommandText = $sql; $reader = $m.ExecuteReader(); $rows = @()
    try {
        while ($reader.Read()) {
            $row = @{}
            for ($i = 0; $i -lt $reader.FieldCount; $i++) {
                $v = $reader.GetValue($i)
                if ($v -is [DateTime]) { $v = $v.ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture) }
                elseif ($v -is [double]) { $v = $v.ToString('0.00####', [Globalization.CultureInfo]::InvariantCulture) }
                elseif ($v -is [DBNull]) { $v = '' }
                $row[$reader.GetName($i)] = $v
            }
            $rows += $row
        }
    } finally { $reader.Close() }
    , $rows
}
function ConvertTo-SqlText([string]$s) { "'" + $s.Replace("'", "''") + "'" }

function Get-Company($r) {
    $c = Open-Company $r $false
    try {
        $info = (Read-Rows $c 'SELECT CompanyName, SerialNumber, DatabaseVersion, DataFileCountry, CurrentFinancialYear, LastMonthInFinancialYear, LockPeriodIsActive, LockPeriodDate FROM DataFileInformation')[0]
        $tax = @(Read-Rows $c 'SELECT TaxCode FROM TaxCodes' | ForEach-Object { $_.TaxCode })
        @{ info = $info; tax_codes = $tax; accounts = (Read-Rows $c 'SELECT AccountID, AccountNumber, AccountName, AccountTypeID, IsInactive, AccountClassificationID FROM Accounts') }
    } finally { $c.Dispose() }
}
function Get-Journals($r) {
    # Every journal added after since_id, plus any with this number. ABSS can replace a number it dislikes.
    $c = Open-Company $r $false
    try {
        $all = Read-Rows $c 'SELECT GeneralJournalID, GeneralJournalNumber, TransactionDate, Memo FROM GeneralJournals'
        $max = 0; foreach ($j in $all) { if ($j.GeneralJournalID -gt $max) { $max = $j.GeneralJournalID } }
        $new = @()
        if ($null -ne $r.since_id) {
            foreach ($j in $all) {
                if ($j.GeneralJournalID -le $r.since_id) { continue }
                $j.lines = Read-Rows $c "SELECT LineNumber, AccountID, TaxExclusiveAmount, TaxInclusiveAmount, TaxCodeID, LineMemo FROM GeneralJournalLines WHERE GeneralJournalID = $([int]$j.GeneralJournalID)"
                $new += $j
            }
        }
        @{ max_id = $max; same_number = @($all | Where-Object { $_.GeneralJournalNumber -eq $r.number }).Count; added = @($new) }
    } finally { $c.Dispose() }
}

function Import-Journal($r) {
    if (@(Get-RunningAbss).Count) { return @{ sent = $false; committed = $false; messages = @(@{ code = 0; text = 'ABSS is open. Save your work and close it first.' }) } }
    $script:notes = @()
    function Add-Messages($errors) { foreach ($e in $errors) { $script:notes += @{ code = [int]$e.NativeError; text = [string]$e.Message } } }
    $sent = $false; $committed = $false; $c = $null; $tx = $null
    # ABSS asks for administrator rights at launch, which this ordinary process cannot give. Start it with
    # the same ordinary rights instead. This affects only the copy the driver starts, not the PC's settings.
    $env:__COMPAT_LAYER = 'RunAsInvoker'
    try {
        $c = Open-Company $r $true
        $c.add_InfoMessage({ param($s, $e) Add-Messages $e.Errors })
        # ABSS reads dates by the Windows regional settings. The rehearsal found out which format works here.
        $plain = [Globalization.CultureInfo]::InvariantCulture
        $when = [DateTime]::ParseExact($r.journal.date, 'yyyy-MM-dd', $plain).ToString($r.date_format, $plain)
        $rows = @()
        foreach ($l in $r.journal.lines) {
            if ($l.account -notmatch '^\d{5}$' -or $l.debit -notmatch '^\d+\.\d\d$' -or $l.credit -notmatch '^\d+\.\d\d$') { throw 'Invalid journal line' }
            $rows += '(' + ((ConvertTo-SqlText $r.journal.number), (ConvertTo-SqlText $when), (ConvertTo-SqlText $r.journal.memo), "''", $l.account,
                $l.debit, $l.debit, $l.credit, $l.credit, (ConvertTo-SqlText $r.tax_code), (ConvertTo-SqlText $l.memo) -join ', ') + ')'
        }
        $sql = 'INSERT INTO Import_General_Journals (JournalNumber, JournalDate, Memo, Inclusive, AccountNumber, DebitExTaxAmount, DebitIncTaxAmount, CreditExTaxAmount, CreditIncTaxAmount, TaxCode, AllocationMemo) VALUES (' + ($rows -join ', ') + ')'
        if ($sql.Length -gt 32000) { throw 'This journal is too long for the ABSS driver. Split it.' }
        $tx = $c.BeginTransaction(); $m = $c.CreateCommand(); $m.Transaction = $tx; $m.CommandTimeout = 90
        $sent = $true
        foreach ($q in $sql, 'END TRANSACTION') { $m.CommandText = $q; [void]$m.ExecuteNonQuery() }
        $tx.Commit(); $committed = $true
    } catch {
        $inner = $_.Exception; while ($inner.InnerException) { $inner = $inner.InnerException }
        if ($inner -is [System.Data.Odbc.OdbcException]) { Add-Messages $inner.Errors } else { $script:notes += @{ code = 0; text = $inner.Message } }
        if ($tx) { try { $tx.Rollback() } catch { } }
    } finally { if ($c) { $c.Dispose() }; [System.Data.Odbc.OdbcConnection]::ReleaseObjectPool() }
    @{ sent = $sent; committed = $committed; messages = @($script:notes) }
}

function Get-ImportMessages($r) {
    $c = Open-Company $r $false
    try {
        $out = @()
        foreach ($code in $r.codes) {
            $n = [int]$code; $q = $null
            if ($n -ge 1 -and $n -lt 10000) { $q = "SELECT Description FROM ImportWarnings WHERE ImportWarningID = $n" }
            elseif ($n -ge 10000 -and $n -lt 20000) { $q = "SELECT Description FROM ImportErrors WHERE ImportErrorID = $($n - 10000)" }
            if ($q) { foreach ($row in (Read-Rows $c $q)) { $out += @{ code = $n; text = $row.Description } } }
        }
        @{ messages = @($out) }
    } finally { $c.Dispose() }
}

try {
    $request = ConvertFrom-Json ([Console]::In.ReadToEnd())
    $data = switch ($request.action) {
        'discover' { Find-Abss }
        'company' { Get-Company $request }
        'journals' { Get-Journals $request }
        'import' { Import-Journal $request }
        'messages' { Get-ImportMessages $request }
        default { throw 'Unknown action' }
    }
    Send-Reply @{ ok = $true; data = $data }
} catch {
    $inner = $_.Exception; while ($inner.InnerException) { $inner = $inner.InnerException }
    $code = 0; if ($inner -is [System.Data.Odbc.OdbcException] -and $inner.Errors.Count) { $code = [int]$inner.Errors[0].NativeError }
    Send-Reply @{ ok = $false; code = $code; error = $inner.Message }
}
