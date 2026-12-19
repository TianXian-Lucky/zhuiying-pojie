@echo off
rem Build 追影绕过助手.exe from src\ProxyKit.cs with data\blob_*.txt embedded.
rem Requires .NET Framework 4.x csc.exe (ships with Windows 10/11).
setlocal
set "ROOT=%~dp0"
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%SystemRoot%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
set "OUT=%ROOT%dist\追影绕过助手.exe"
"%CSC%" /nologo /target:exe "/out:%OUT%" "/resource:%ROOT%data\blob_card.txt,BlobCard" "/resource:%ROOT%data\blob_nopopup.txt,BlobNopopup" "%ROOT%src\ProxyKit.cs"
if errorlevel 1 (
  echo BUILD FAILED
  exit /b 1
)
echo built: %OUT%
endlocal