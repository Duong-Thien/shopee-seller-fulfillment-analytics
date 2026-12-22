# Chạy 1 file DAX trên Power BI Desktop đang mở (chỉ đọc). Cổng: %LOCALAPPDATA%\Microsoft\Power BI Desktop\AnalysisServicesWorkspaces\*\Data\msmdsrv.port.txt
# powershell -NoProfile -ExecutionPolicy Bypass -File python/run_dax.ps1 -QueryFile pbi/dax/kpi_reconciliation.dax -Port <port>
param([string]$QueryFile, [int]$Port = 50653)
Add-Type -Path "C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll"
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$conn.Open()
$cmd = $conn.CreateCommand(); $cmd.CommandText = [IO.File]::ReadAllText($QueryFile)
$r = $cmd.ExecuteReader()
$cols = 0..($r.FieldCount-1) | ForEach-Object { $r.GetName($_) }
$out = @(); while ($r.Read()) { $o = [ordered]@{}; foreach ($i in 0..($r.FieldCount-1)) { $o[$cols[$i]] = $r.GetValue($i) }; $out += [pscustomobject]$o }
$conn.Close()
$out | ConvertTo-Json -Depth 3
