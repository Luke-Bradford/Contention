// Compiles simcore/src/destruction_cells.cpp (plain C++20, ADR-0002) into the Contention module as its own translation
// unit, exactly as the CMake build does (bUseUnity is off for this module, so files are never merged and
// simcore's anonymous namespaces stay file-local). No Unreal headers here on purpose.
// One wrapper per file in add_library(simcore ...) in simcore/CMakeLists.txt: keep the two lists in sync.
#include "../../../../simcore/src/destruction_cells.cpp"
