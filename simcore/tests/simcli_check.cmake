# Runs simcli and checks both its exit code and its output (ctest's PASS_REGULAR_EXPRESSION alone would
# ignore the exit code). cmake -DSIMCLI=<exe> -DARGS=<;-list> -DEXPECT_EXIT=<n> -DEXPECT=<regex> -P this
string(REPLACE "|" ";" ARGS "${ARGS}")
execute_process(COMMAND ${SIMCLI} ${ARGS} RESULT_VARIABLE code OUTPUT_VARIABLE out ERROR_VARIABLE err)
message("${out}${err}")
if(NOT code EQUAL EXPECT_EXIT)
    message(FATAL_ERROR "simcli exited ${code}, expected ${EXPECT_EXIT}")
endif()
if(NOT "${out}${err}" MATCHES "${EXPECT}")
    message(FATAL_ERROR "simcli output does not match: ${EXPECT}")
endif()
