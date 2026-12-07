// Compiles simcore (plain C++20, ADR-0002) into the Contention module. No Unreal headers here on
// purpose: this translation unit sees exactly what the CMake build sees. simcore is compiled here and
// not in a module of its own because editor builds make each module a DLL and simcore has no export
// macros (it must not know about Unreal).
// Keep this list in sync with add_library(simcore ...) in simcore/CMakeLists.txt.
#include "../../../simcore/src/data.cpp"
#include "../../../simcore/src/grid.cpp"
#include "../../../simcore/src/path.cpp"
#include "../../../simcore/src/scenario.cpp"
#include "../../../simcore/src/world.cpp"
