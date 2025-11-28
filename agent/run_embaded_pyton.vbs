Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

currentFolder = fso.GetParentFolderName(WScript.ScriptFullName)
pythonExe = currentFolder & "\python313\pythonw.exe"
scriptPath = currentFolder & "\agent.py"

cmd = """" & pythonExe & """ """ & scriptPath & """"
WshShell.Run cmd, 0, False
