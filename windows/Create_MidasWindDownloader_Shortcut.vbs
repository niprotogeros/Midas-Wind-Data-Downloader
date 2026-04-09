Option Explicit
Dim fso, shell, scriptDir, target, iconPath, workingDir, shortcutPath

Set fso   = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

' Determine the directory where this script resides
scriptDir   = fso.GetParentFolderName(WScript.ScriptFullName)

' Set the batch file to run. Assumes launch_midas_wind_downloader.bat is in the same folder.
target      = fso.BuildPath(scriptDir, "launch_midas_wind_downloader.bat")

' Icon file (in the same folder)
iconPath    = fso.BuildPath(scriptDir, "MidasWindDownloader.ico")

' Working directory = repo root (parent of the windows folder)
workingDir  = fso.GetAbsolutePathName(fso.BuildPath(scriptDir, ".."))

shortcutPath = shell.SpecialFolders("Desktop") & "\MIDAS Wind Downloader.lnk"

Dim lnk
Set lnk = shell.CreateShortcut(shortcutPath)
lnk.TargetPath       = target
lnk.IconLocation     = iconPath
lnk.WorkingDirectory = workingDir
lnk.WindowStyle      = 1 ' normal window
lnk.Description      = "Launch the MIDAS Wind Downloader GUI"
lnk.Save

WScript.Echo "Shortcut created: " & shortcutPath
