cmake_minimum_required(VERSION 3.22)

#
# This file is generated only once,
# and is not re-generated if converter is called multiple times.
#
# User is free to modify the file as much as necessary
#

# Setup compiler settings
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS ON)

# Define the build type
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Debug")
endif()

include(cmake/gcc-arm-none-eabi.cmake)

# Set the project name
set(CMAKE_PROJECT_NAME NucleoIKS01A3)

# Enable compile command to ease indexing with e.g. clangd
set(CMAKE_EXPORT_COMPILE_COMMANDS TRUE)

# Core project settings
project(${CMAKE_PROJECT_NAME})
message("Build type: " ${CMAKE_BUILD_TYPE})

# Enable CMake support for ASM and C languages
enable_language(C ASM)

# Create an executable object type
add_executable(${CMAKE_PROJECT_NAME})

# Add STM32CubeMX generated sources
add_subdirectory(cmake/stm32cubemx)
add_subdirectory(${CMAKE_SOURCE_DIR}/../DSP-lib external)

# Link directories setup
target_link_directories(${CMAKE_PROJECT_NAME} PRIVATE

    # Add user defined library search paths
)

# Add sources to executable
target_sources(${CMAKE_PROJECT_NAME} PRIVATE
    lsm6dso-pid/lsm6dso_reg.c
    Core/Src/IMU/IMU.c
    Core/Src/HAL/IRQ_Handler.c
    Core/Src/HAL/Time.c

    # Add user sources here
)

# Add include paths
target_include_directories(${CMAKE_PROJECT_NAME} PRIVATE
    lsm6dso-pid/
    Core/Inc/
    Core/Inc/IMU/
    Core/Inc/HAL/

    # Add user defined include paths
)

# Add project symbols (macros)
target_compile_definitions(${CMAKE_PROJECT_NAME} PRIVATE

    # Add user defined symbols
)

set(DSP_LIB_OPTS
    -Wall -Wextra -fdiagnostics-color=always
    $<$<CONFIG:Debug>:-O0 -g>
    $<$<CONFIG:Release>:-O3 -DNDEBUG >)

target_compile_options(DSP-lib PRIVATE
    ${DSP_LIB_OPTS}
)

target_link_options(DSP-lib PRIVATE
    ${DSP_LIB_OPTS}
)

add_compile_options(-fstack-usage)

# Remove wrong libob.a library dependency when using cpp files
list(REMOVE_ITEM CMAKE_C_IMPLICIT_LINK_LIBRARIES ob)

# Add linked libraries
target_link_libraries(${CMAKE_PROJECT_NAME}
    DSP-lib
    stm32cubemx
    m

    # Add user defined libraries
)
