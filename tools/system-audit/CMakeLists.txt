cmake_minimum_required(VERSION 3.21)
project(gambiarra_system_audit LANGUAGES CXX)

if(NOT WIN32)
  message(FATAL_ERROR "gambiarra-system-audit is a Windows-only read-only probe")
endif()

add_executable(gambiarra-system-audit system-audit.cpp)
target_compile_features(gambiarra-system-audit PRIVATE cxx_std_17)
target_compile_definitions(gambiarra-system-audit PRIVATE UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX)
target_compile_options(gambiarra-system-audit PRIVATE /W4 /permissive- /EHsc)
target_link_libraries(gambiarra-system-audit PRIVATE advapi32 d3d12 dxgi ole32 powrprof psapi setupapi)
