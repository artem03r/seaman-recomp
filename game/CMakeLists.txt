set(_seaman_port_args
  TITLE "Seaman"
  OUTPUT_NAME seaman-recomp
  SOURCES
    ${PROJECT_SOURCE_DIR}/src/seaman.cpp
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
