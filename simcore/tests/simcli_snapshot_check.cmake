# Save games (#265): runs simcli twice, plain and with --snapshot-at AT, and fails unless the snapshot loaded
# back with the same hash and both runs print the same final hash.
# cmake -DSIMCLI=<exe> -DARGS=<|-list> -DAT=<tick> -P this
string(REPLACE "|" ";" ARGS "${ARGS}")
execute_process(COMMAND ${SIMCLI} ${ARGS} RESULT_VARIABLE code OUTPUT_VARIABLE plain ERROR_VARIABLE err)
if(NOT code EQUAL 0)
    message(FATAL_ERROR "plain run exited ${code}: ${err}")
endif()
execute_process(COMMAND ${SIMCLI} ${ARGS} --snapshot-at ${AT} RESULT_VARIABLE code OUTPUT_VARIABLE snap
                ERROR_VARIABLE err)
message("${snap}${err}")
if(NOT code EQUAL 0)
    message(FATAL_ERROR "snapshot run exited ${code}: ${err}")
endif()
if(NOT snap MATCHES "snapshot at ${AT} bytes [0-9]+ same hash")
    message(FATAL_ERROR "no 'snapshot at ${AT} ... same hash' line")
endif()
string(REGEX MATCH "final hash [0-9a-f]+" a "${plain}")
string(REGEX MATCH "final hash [0-9a-f]+" b "${snap}")
if(a STREQUAL "" OR NOT a STREQUAL b)
    message(FATAL_ERROR "plain '${a}' != snapshot '${b}'")
endif()
message("both: ${a}")
