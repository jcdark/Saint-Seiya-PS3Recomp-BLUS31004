# Extensão de build do port — dia 44 (Notas/PORT-PLANO_v2, item A1): /O1 nos TUs do lift PPU.
#
# Entra pelo configure do build otimizado:
#
#   cmake -S game -B game/build_opt -G Ninja -DCMAKE_BUILD_TYPE=Release \
#         ... -DPORT_EXTENSIONS=<este arquivo>
#
# Por quê: em Release o CMake dá /O2 a tudo. O lift PPU são 84 TUs de ~600 mil
# linhas cada; /O2 inlina agressivo e incha o .text e o custo (tempo e RAM) de
# compilação. /O1 (tamanho mínimo) é o nível que o próprio game/CMakeLists.txt
# valida para esses TUs (comentário em "Compiler-specific flags"). As opções de
# SOURCE entram depois das do config na linha de comando — é o que o comentário do
# SPU em game/CMakeLists.txt já usa ("the last -O on the line wins") —, então este
# /O1 é o último "-O" da linha e vence o /O2 do Release. O SPU segue com -O2 e o
# runtime (ps3recomp_runtime) com -O2.
#
# A lista repete "/w;/bigobj": set_source_files_properties SUBSTITUI a propriedade
# inteira, e game/CMakeLists.txt já põe essas duas nestes sources (bloco MSVC).
#
# Este arquivo roda depois de o alvo existir (cmake/PortExtensions.cmake), portanto
# enxerga RECOMP_SOURCES e RECOMP_SOURCE_COUNT do diretório do jogo.
if(NOT MSVC)
    message(FATAL_ERROR "lift_o1.cmake: feito para clang-cl/MSVC (flag /O1)")
endif()

set_source_files_properties(${RECOMP_SOURCES} PROPERTIES
    COMPILE_OPTIONS "/w;/bigobj;/O1")

message(STATUS "Build extension: lift PPU com /O1 (${RECOMP_SOURCE_COUNT} TUs)")
