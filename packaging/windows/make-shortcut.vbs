Dim dir, shell, fso, link, targets, t
dir = WScript.Arguments(0)
Set shell = CreateObject("WScript.Shell")
targets = Array(shell.SpecialFolders("AllUsersDesktop"), shell.SpecialFolders("AllUsersPrograms"))
For Each t In targets
  On Error Resume Next
  Set link = shell.CreateShortcut(t & "\xhs-cli.lnk")
  link.TargetPath = dir & "xhs-cli-gui.cmd"
  link.WorkingDirectory = dir
  link.Description = "xhs-cli"
  link.Save
  On Error Goto 0
Next
