# get-downloads.ps1  -- prints the user's real Downloads folder (one line, no trailing CR issues)
# Works in Windows PowerShell 5.1 and PowerShell 7 on Windows. ASCII only on purpose (PS 5.1 reads BOM-less files as ANSI).
# Exit codes: 0 ok, 1 could not resolve.
# Order: (1) SHGetKnownFolderPath  (2) Shell.Application  (3) registry  (4) %USERPROFILE%\Downloads
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }   # keep non-ASCII profile names intact
$guid = '374DE290-123F-4565-9164-39C4925E467B'   # FOLDERID_Downloads

function Test-Dir([string]$p) {
    return ($p -and (Test-Path -LiteralPath $p -PathType Container))
}

function Get-FromKnownFolderApi {
    # Blocked in Constrained Language Mode (AppLocker/WDAC): Add-Type cannot compile C# there.
    if (-not ('ZypheryonKnownFolder' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ZypheryonKnownFolder {
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    private static extern int SHGetKnownFolderPath([MarshalAs(UnmanagedType.LPStruct)] Guid rfid, uint dwFlags, IntPtr hToken, out IntPtr ppszPath);
    public static string Get(Guid id) {
        IntPtr p;
        int hr = SHGetKnownFolderPath(id, 0, IntPtr.Zero, out p);
        if (hr != 0) { Marshal.ThrowExceptionForHR(hr); }
        try { return Marshal.PtrToStringUni(p); } finally { Marshal.FreeCoTaskMem(p); }
    }
}
'@
    }
    return [ZypheryonKnownFolder]::Get([Guid]$guid)
}

function Get-FromShellApplication {
    return (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path
}

function Get-FromRegistry {
    $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
    $v = (Get-ItemProperty -LiteralPath $key -Name ('{' + $guid + '}') -ErrorAction Stop).('{' + $guid + '}')
    return [Environment]::ExpandEnvironmentVariables($v)
}

$candidates = @(
    { Get-FromKnownFolderApi },
    { Get-FromShellApplication },
    { Get-FromRegistry },
    { Join-Path ([Environment]::GetFolderPath('UserProfile')) 'Downloads' }
)
foreach ($c in $candidates) {
    try {
        $p = & $c
        if (Test-Dir $p) { [Console]::Out.WriteLine($p); exit 0 }
    } catch { }
}
[Console]::Error.WriteLine('ERROR: could not resolve the Downloads folder')
exit 1
