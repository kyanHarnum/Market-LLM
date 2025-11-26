@echo off
set "PROJ=D:\market_llm_starter"
set "PY=%PROJ%\.venv\Scripts\python.exe"
set "LOG=%PROJ%\logs\collect_eod.log"
pushd "%PROJ%"
"%PY%" -m src.collect_eod >> "%LOG%" 2>&1
"%PY%" -m src.make_dataset >> "%LOG%" 2>&1
"%PY%" -m src.train_model >> "%LOG%" 2>&1
popd
