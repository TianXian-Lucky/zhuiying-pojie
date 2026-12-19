@echo off
rem Regenerate data\ (fake_card.html / blob_*.txt / inject.ab) from data\ inputs.
setlocal
set "ROOT=%~dp0"
python "%ROOT%src\make_fake_html.py" "%ROOT%data\card_page_orig.html" "%ROOT%data\fake_card.html"
if errorlevel 1 exit /b 1
python "%ROOT%src\make_blobs.py"
if errorlevel 1 exit /b 1
python "%ROOT%src\make_inject.py"
if errorlevel 1 exit /b 1
echo data regenerated.
endlocal