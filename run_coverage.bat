@echo off
rem run_coverage.bat - pokryti kodu testy (kolik radku kodu testy spustily).
rem Jen zkratka: spusti nastroj cpy se spravnymi volbami. Primo se pise:
rem     .\cpy test --coverage          tabulka v terminalu
rem     .\cpy test --coverage --html   navic stranka htmlcov\index.html
rem                                    s obarvenym kodem (otevre se v prohlizeci)
rem Dalsi slova se predaji dal, napr. jen nektere testy: run_coverage test_wheel
echo Spoustim: .\cpy test --coverage --html %*
echo (priste staci napsat primo tento prikaz; napoveda: .\cpy help)
echo.
call "%~dp0cpy.cmd" test --coverage --html %*
