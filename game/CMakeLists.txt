# Developer test aids (memory pokes and RAM dumps driven by tools/savelab.py). OFF by default so
# release builds never contain them: nothing of src/test_aids.cpp is compiled or linked.
option(SEAMAN_DEV_TEST_AIDS "Build the SEAMAN_POKE / SEAMAN_RAMDUMP test aids (never for releases)" OFF)

set(_seaman_sources ${PROJECT_SOURCE_DIR}/src/seaman.cpp)
if(SEAMAN_DEV_TEST_AIDS)
  list(APPEND _seaman_sources ${PROJECT_SOURCE_DIR}/src/test_aids.cpp)
endif()

set(_seaman_port_args
  TITLE "Seaman"
  OUTPUT_NAME seaman-recomp
  SOURCES
    ${_seaman_sources}
)

if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/icon.png")
  list(APPEND _seaman_port_args ICON "${CMAKE_CURRENT_SOURCE_DIR}/icon.png")
endif()
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/icon.ico")
  list(APPEND _seaman_port_args ICON_ICO "${CMAKE_CURRENT_SOURCE_DIR}/icon.ico")
endif()
if(IS_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/launcher")
  list(APPEND _seaman_port_args LAUNCHER_DIR "${CMAKE_CURRENT_SOURCE_DIR}/launcher")
endif()

dreamcomp_add_port(seaman ${_seaman_port_args})
if(SEAMAN_DEV_TEST_AIDS)
  target_compile_definitions(seaman_boot PRIVATE SEAMAN_DEV_TEST_AIDS=1)
  message(STATUS "Seaman: developer test aids are ON (do not ship this build)")
endif()
