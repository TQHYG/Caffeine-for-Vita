function(caffeine_compile_options target)
  target_compile_options("${target}" PRIVATE
    -Wall
    -Wextra
    $<$<COMPILE_LANGUAGE:C>:-Werror=strict-prototypes>
    -Werror=format-security
    -Werror=unused-function
    -Wformat=2
    -ffile-prefix-map=${CMAKE_SOURCE_DIR}/src/=
  )
  target_compile_options("${target}" PRIVATE
    $<$<COMPILE_LANGUAGE:CXX>:-fno-exceptions>
    $<$<COMPILE_LANGUAGE:CXX>:-fno-rtti>
  )
endfunction()

function(caffeine_link_options target)
  target_link_options("${target}" PRIVATE
    -Wl,-e,module_start
    -Wl,-q
    -nostdlib
  )
endfunction()
