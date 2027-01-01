cmake_minimum_required(VERSION 3.22)
project(AukuLocal LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_INTERPROCEDURAL_OPTIMIZATION OFF)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
foreach(x LLAMA_BUILD_COMMON LLAMA_BUILD_TESTS LLAMA_BUILD_TOOLS LLAMA_BUILD_EXAMPLES LLAMA_BUILD_SERVER LLAMA_BUILD_APP LLAMA_BUILD_UI LLAMA_SUBPROCESS LLAMA_CURL LLAMA_OPENSSL LLAMA_BUILD_MTMD LLAMA_BUILD_IS_DEV GGML_NATIVE GGML_BACKEND_DL GGML_OPENMP GGML_OPENMP_FETCH GGML_CPU_KLEIDIAI GGML_CPU_ALL_VARIANTS GGML_LLAMAFILE GGML_AVX GGML_AVX2 GGML_AVX_VNNI GGML_AVX512 GGML_BMI2 GGML_FMA GGML_F16C GGML_RPC GGML_CUDA GGML_VULKAN GGML_CPU_REPACK)
  set(${x} OFF CACHE BOOL "" FORCE)
endforeach()
set(FETCHCONTENT_FULLY_DISCONNECTED ON CACHE BOOL "" FORCE)
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -DNDEBUG -fstack-protector-strong -ffunction-sections -fdata-sections -fvisibility=hidden")
set(CMAKE_C_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE}")
if(ANDROID_ABI STREQUAL "arm64-v8a")
  set(GGML_CPU_ARM_ARCH "armv8-a" CACHE STRING "" FORCE)
endif()
# Normalise native source paths across build locations before expanding __FILE__.
add_compile_options(
    "-ffile-prefix-map=${LLAMA_SOURCE}=vendor/llama.cpp"
    "-ffile-prefix-map=${CMAKE_CURRENT_SOURCE_DIR}=mobile/native"
    "-ffile-prefix-map=${CMAKE_BINARY_DIR}=build/android"
)
add_subdirectory("${LLAMA_SOURCE}" llama-build)
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/auku.cpp")
  add_library(auku SHARED auku.cpp)
  target_link_libraries(auku PRIVATE llama android log)
  target_link_options(auku PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,relro" "-Wl,-z,now" "-Wl,-z,noexecstack" "-Wl,--exclude-libs,ALL" "-Wl,--gc-sections")
endif()
