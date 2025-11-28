Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' Get folder where this VBS file is located
currentFolder = fso.GetParentFolderName(WScript.ScriptFullName)

' Python script path
scriptPath = currentFolder & "\server.py"

' Command: run system python silently
cmd = "cmd.exe /c python """ & scriptPath & """"

' Run hidden (0 = invisible)
WshShell.Run cmd, 0, False
