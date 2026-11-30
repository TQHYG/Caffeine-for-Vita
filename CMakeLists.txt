cmake_minimum_required(VERSION 3.16)

if(NOT DEFINED CMAKE_TOOLCHAIN_FILE)
  if(DEFINED ENV{VITASDK})
    set(CMAKE_TOOLCHAIN_FILE "$ENV{VITASDK}/share/vita.toolchain.cmake" CACHE PATH "VitaSDK toolchain")
  else()
    message(FATAL_ERROR "Set VITASDK before configuring this project")
  endif()
endif()

project(caffeine VERSION 2.0.0 LANGUAGES C CXX)

include("$ENV{VITASDK}/share/vita.cmake" REQUIRED)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include("${CMAKE_SOURCE_DIR}/cmake/common.cmake" REQUIRED)

add_subdirectory(third_party/paf)

set(EXPORTS_YML "${CMAKE_BINARY_DIR}/caffeine.yml")
set(RESOURCE_RCO "${CMAKE_SOURCE_DIR}/resource/caffeine.rco")

configure_file("${CMAKE_SOURCE_DIR}/caffeine.yml.in" "${EXPORTS_YML}" @ONLY)

add_executable(${PROJECT_NAME}
  src/main.cpp
  src/caffeine_impose.cpp
  src/power_worker.c
)

target_compile_definitions(${PROJECT_NAME} PRIVATE
  ENABLE_VITASDK_BUILD_ASSERT
)

caffeine_compile_options(${PROJECT_NAME})
caffeine_link_options(${PROJECT_NAME})

target_link_libraries(${PROJECT_NAME} PRIVATE
  gcc
  SceIofilemgr_stub
  SceKernelThreadMgr_stub
  SceLibKernel_stub
  SceProcessmgr_stub
  taihen_stub
  paf
)

add_dependencies(${PROJECT_NAME} paf_stubs)

vita_create_self(${PROJECT_NAME}.suprx
  ${PROJECT_NAME}
  CONFIG "${EXPORTS_YML}"
  UNSAFE
)

if(NOT EXISTS "${RESOURCE_RCO}")
  message(FATAL_ERROR "${RESOURCE_RCO} is missing. Run ./tools/build_rco.sh to generate it.")
endif()

add_custom_command(TARGET ${PROJECT_NAME} POST_BUILD
  COMMAND "${CMAKE_COMMAND}" -E copy_if_different "${RESOURCE_RCO}"
          "${CMAKE_BINARY_DIR}/${PROJECT_NAME}.rco"
  COMMENT "Staging ${PROJECT_NAME}.rco next to ${PROJECT_NAME}.suprx"
  VERBATIM
)
