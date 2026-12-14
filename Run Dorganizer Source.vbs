Option Explicit

Dim fso, shell, root, pythonw, source
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

root = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = root & "\.venv\Scripts\pythonw.exe"
source = root & "\app.py"

If Not fso.FileExists(pythonw) Then
    MsgBox "The source virtual environment is missing. Run the setup script first." & vbCrLf & pythonw, vbExclamation, "Dorganizer Source"
    WScript.Quit 1
End If

If Not fso.FileExists(source) Then
    MsgBox "app.py was not found in the source folder." & vbCrLf & source, vbCritical, "Dorganizer Source"
    WScript.Quit 1
End If

shell.CurrentDirectory = root
shell.Run Chr(34) & pythonw & Chr(34) & " " & Chr(34) & source & Chr(34), 0, False
