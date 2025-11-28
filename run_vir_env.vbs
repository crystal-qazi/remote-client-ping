Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' Get folder where the VBS is located
currentFolder = fso.GetParentFolderName(WScript.ScriptFullName)

' Activation batch file
activateBat = currentFolder & "\.venv\Scripts\activate.bat"

' Python script to run
scriptPath = currentFolder & "\server.py"

' Build command: activate venv → run python → exit
cmd = "cmd.exe /c """ & activateBat & " && python """ & scriptPath & """""" 


WshShell.Run cmd, 0, False
