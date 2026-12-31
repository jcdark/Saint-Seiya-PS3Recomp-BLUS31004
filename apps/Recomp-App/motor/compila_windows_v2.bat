@echo off
rem Compila o port do zero. Uso: compila_windows_v1.bat PS3RECOMP FONTE SAIDA     (FONTE = conversao ja corrigida, com a pasta spu dentro)
setlocal
set "VS=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools"
set "CM=%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake"
call "%VS%\VC\Auxiliary\Build\vcvarsall.bat" x64 >nul || exit /b 8
rem pilha da linha principal = 256 MB (obrigatorio)
set "LINK=/STACK:0x10000000"
echo inicio %TIME%
"%CM%\CMake\bin\cmake.exe" -S "%~1\game" -B "%~3" -G Ninja -DCMAKE_MAKE_PROGRAM="%CM%\Ninja\ninja.exe" -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER="C:/Program Files/LLVM/bin/clang-cl.exe" -DCMAKE_CXX_COMPILER="C:/Program Files/LLVM/bin/clang-cl.exe" -DPS3RECOMP_DIR="%~1" -DRECOMP_DIR="%~2" -DSPU_DIR="%~2\spu" -DPORT_EXTENSIONS="%~1/game/cmake/lift_o1.cmake" -DPS3RECOMP_FFMPEG_RUNTIME=OFF || exit /b 9
"%CM%\Ninja\ninja.exe" -C "%~3" -j8
set RC=%ERRORLEVEL%
echo fim %TIME% ninja=%RC%
exit /b %RC%
