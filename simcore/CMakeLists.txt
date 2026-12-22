cmake_minimum_required(VERSION 3.24)
project(simcore VERSION 0.1.0 LANGUAGES CXX)

# simcore: Contention's engine-agnostic, deterministic simulation library.
# Rule: no Unreal (or any engine) headers in here. See docs/architecture/adr/0002.

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(SIMCORE_BUILD_TESTS "Build simcore unit tests" ON)
option(SIMCORE_BUILD_TOOLS "Build simcli and other tools" ON)

add_library(simcore
    src/arcs.cpp
    src/breach.cpp
    src/building.cpp
    src/carry.cpp
    src/commander.cpp
    src/data.cpp
    src/delegation.cpp
    src/destruction.cpp
    src/destruction_cells.cpp
    src/destruction_trees.cpp
    src/fire.cpp
    src/garrison.cpp
    src/grenade.cpp
    src/grid.cpp
    src/hulks.cpp
    src/indirect.cpp
    src/json.cpp
    src/los.cpp
    src/map.cpp
    src/missile.cpp
    src/path.cpp
    src/ram.cpp
    src/scenario.cpp
    src/sections.cpp
    src/smoke.cpp
    src/snapshot.cpp
    src/transport.cpp
    src/vehicle.cpp
    src/victory.cpp
    src/weather.cpp
    src/world.cpp
)
target_include_directories(simcore PUBLIC include)

if(MSVC)
    # Unreal builds simcore through the SimCore_*.cpp wrappers with shadowing (C4456-C4459) as an error,
    # so it is an error here too: a /W4 warning passed CI once (#643) and broke the UE build.
    target_compile_options(simcore PRIVATE /W4 /permissive- /fp:precise /we4456 /we4457 /we4458 /we4459)
else()
    # -ffp-contract=off stops the compiler fusing multiply-adds differently on
    # different machines, one of the cheap determinism rules (ADR-0003).
    target_compile_options(simcore PRIVATE -Wall -Wextra -Wpedantic -Wshadow -Werror=shadow -ffp-contract=off)
endif()

# The simcli modules that simcore_tests tests too: --orders (#1318, orders_file.*) and --showcase-stats (#1353,
# showcase_stats.*). One library, so each is compiled once.
if(SIMCORE_BUILD_TOOLS OR SIMCORE_BUILD_TESTS)
    add_library(simcli_modules STATIC tools/simcli/orders_file.cpp tools/simcli/showcase_stats.cpp)
    target_include_directories(simcli_modules PUBLIC tools/simcli)
    target_link_libraries(simcli_modules PUBLIC simcore)
endif()

if(SIMCORE_BUILD_TOOLS)
    add_executable(simcli tools/simcli/main.cpp)
    target_link_libraries(simcli PRIVATE simcli_modules)
    add_executable(pathbench bench/pathbench.cpp)
    target_link_libraries(pathbench PRIVATE simcore)
endif()

if(SIMCORE_BUILD_TESTS)
    enable_testing()
    include(FetchContent)
    # doctest's own CMakeLists declares an ancient minimum version that CMake 4
    # (on GitHub's runners) rejects. This lets it configure under CMake 4.
    set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
    FetchContent_Declare(doctest
        GIT_REPOSITORY https://github.com/doctest/doctest.git
        GIT_TAG v2.4.11
        GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(doctest)

    add_executable(simcore_tests
        tests/test_main.cpp
        tests/test_arcs.cpp
        tests/test_arcs_teams.cpp
        tests/test_breach.cpp
        tests/test_building.cpp
        tests/test_combat.cpp
        tests/test_commander.cpp
        tests/test_cover.cpp
        tests/test_cover_use.cpp
        tests/test_man_target.cpp
        tests/test_ram.cpp
        tests/test_sections.cpp
        tests/test_data.cpp
        tests/test_delegation.cpp
        tests/test_destruction.cpp
        tests/test_destruction_buildings.cpp
        tests/test_destruction_cells.cpp
        tests/test_destruction_trees.cpp
        tests/test_grid.cpp
        tests/test_height_sight.cpp
        tests/test_hulks.cpp
        tests/test_indirect.cpp
        tests/test_json.cpp
        tests/test_los.cpp
        tests/test_map.cpp
        tests/test_missile.cpp
        tests/test_orders.cpp
        tests/test_spotting.cpp
        tests/test_optics.cpp
        tests/test_suppression.cpp
        tests/test_takecover.cpp
        tests/test_planhalt.cpp
        tests/test_path.cpp
        tests/test_props.cpp
        tests/test_pathmove.cpp
        tests/test_rng.cpp
        tests/test_scenario.cpp
        tests/test_smoke.cpp
        tests/test_snapshot.cpp
        tests/test_world.cpp
        tests/test_formation.cpp
        tests/test_garrison.cpp
        tests/test_grenade.cpp
        tests/test_transport.cpp
        tests/test_building_damage.cpp
        tests/test_carry.cpp
        tests/test_crossing.cpp
        tests/test_cue.cpp
        tests/test_construction.cpp
        tests/test_fire.cpp
        tests/test_vehicle.cpp
        tests/test_vehicle_damage.cpp
        tests/test_vpath.cpp
        tests/test_slice.cpp
        tests/test_victory.cpp
        tests/test_weather.cpp
        tests/test_dust.cpp
        tests/test_determinism.cpp
        tests/test_orders_file.cpp
        tests/test_showcase_stats.cpp
    )
    target_link_libraries(simcore_tests PRIVATE simcli_modules doctest::doctest)
    # Lets a test load the real balance files, so a bad edit to data/ fails here too.
    target_compile_definitions(simcore_tests PRIVATE
        CONTENTION_DATA_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../data"
        CONTENTION_PLANS_DIR="${CMAKE_CURRENT_SOURCE_DIR}/tests/plans")
    add_test(NAME simcore_tests COMMAND simcore_tests)
    if(SIMCORE_BUILD_TOOLS)
        # simcli --advance-to (#131): the map 01 reference run exits 0 and fires; a bad point exits 2 with
        # the --advance-to message (not a crash or a load failure). Arguments travel |-separated.
        set(SIMCLI_MAP01_ARGS "--seed|1|--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--map-file|${CMAKE_CURRENT_SOURCE_DIR}/../data/maps/greybox_01/map.json")
        set(SIMCLI_MAP_ARGS "${SIMCLI_MAP01_ARGS}|--scenario|demo")
        set(SIMCLI_CHECK ${CMAKE_CURRENT_SOURCE_DIR}/tests/simcli_check.cmake)
        add_test(NAME simcli_advance COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|4800|--advance-to|512,520" -DEXPECT_EXIT=0
            "-DEXPECT=shots [1-9][0-9]* kills" -P ${SIMCLI_CHECK})
        # T-COV-12 (#173, formations.md 11.10): defenders halting by map 01's wall take cover, so rounds hit it.
        # --arcs 0 (#929): the geometry was found before crew weapons had arcs and set-up; the MG teams of this
        # fixture would sit out their set-up and fire only inside 90 degrees, which is arcs.md's own test.
        # Seed 4 (#1323): a cover hit here is rare (main, seeds 1-6: 1, 1, 1, 4, 2, 0); seed 1's single hit
        # went with height in sight (seeds 1-6: 0, 2, 0, 2, 1, 0). Seed 4 has 4 on main and 2 with the rule.
        string(REPLACE "--seed|1|" "--seed|4|" SIMCLI_HOLD_WALL_ARGS "${SIMCLI_MAP01_ARGS}")
        add_test(NAME simcli_hold_wall COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_HOLD_WALL_ARGS}|--scenario|hold_wall|--ticks|9600|--advance-to|620,428|--arcs|0" -DEXPECT_EXIT=0
            "-DEXPECT=cover hits [1-9][0-9]* " -P ${SIMCLI_CHECK})
        # T-HE-11 (#186, indirect-fire.md 10): the mortar duel launches and lands rounds.
        add_test(NAME simcli_duel COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--duel|1|--ticks|2400" -DEXPECT_EXIT=0
            "-DEXPECT=launches [1-9][0-9]* impacts [1-9][0-9]*" -P ${SIMCLI_CHECK})
        # #816 (combat.md 3.6.5): the firefight fixture prints one line per seed and a median; a bad argument
        # exits 2 with its own message.
        add_test(NAME simcli_firefight COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--firefight|100,light,light|--seeds|3" -DEXPECT_EXIT=0
            "-DEXPECT=firefight seed 3 first_shot [1-9][0-9]* end (broken|wiped) squad [01] dur_s [0-9.]+ alive [0-9]+ [0-9]+\nfirefight median_s [0-9.]+ seeds 3 a_first [0-3]" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_firefight_bad_cover COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--firefight|100,heavy,light" -DEXPECT_EXIT=2
            "-DEXPECT=--firefight needs R,COVER_A,COVER_B" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_firefight_seeds_cap COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--firefight|100,light,light|--seeds|10001" -DEXPECT_EXIT=2
            "-DEXPECT=--seeds 1-10000" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_firefight_seeds_wrap COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--firefight|100,light,light|--seeds|4294967301" -DEXPECT_EXIT=2
            "-DEXPECT=--seeds 1-10000" -P ${SIMCLI_CHECK})
        # --drill bound (#837, drills.md 9): the squad bounds (A and B phases), team A's leader goes at least 15 m
        # in an A phase on average, and no rusher fires. --arcs 0 (#929): its MG team fires all round, as when the
        # fixture was written (arcs.md 5 has its own tests).
        add_test(NAME simcli_drill_bound COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--data|${CMAKE_CURRENT_SOURCE_DIR}/../data|--drill|bound|--arcs|0" -DEXPECT_EXIT=0
            "-DEXPECT=drill bound: phases [1-9][0-9]* A [1-9][0-9]* mean [0-9.]+ ticks, B [1-9][0-9]* mean [0-9.]+ ticks, A advance (1[5-9]|[2-9][0-9])[.][0-9]+ m, rusher shots 0," -P ${SIMCLI_CHECK})
        # T-SMK-10 (#195, combat.md 6.10): map 01's advance with every carrier using smoke at contact; the
        # grenades and salvos go out (the counts and the hash are in the PR that added it).
        add_test(NAME simcli_smoke COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|4800|--advance-to|512,520|--smoke-at|600" -DEXPECT_EXIT=0
            "-DEXPECT=smoke [1-9][0-9]* dropped" -P ${SIMCLI_CHECK})
        # Breaching (#448, engineers.md 14.1): on the slice's forces with no AI, ADC's engineers open a second
        # crossing in the y 300 hedge: one charge placed, one blast, one gap of 3 cells.
        add_test(NAME simcli_breach COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--scenario|slice|--breach|400,301|--ticks|4800" -DEXPECT_EXIT=0
            "-DEXPECT=breach dropped 0 placed 1 blasts 1 gaps 1 cells 3" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_breach_needs_scenario COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--ticks|1|--breach|400,301" -DEXPECT_EXIT=2
            "-DEXPECT=--breach needs --map-file and --scenario" -P ${SIMCLI_CHECK})
        # Save games (#265): a run saved and loaded back mid-way ends on the same hash as the plain run. The
        # battle (paths, cover, suppression), the village garrison under mortar fire (garrisons, rounds,
        # building damage) and AI vs a delegated player (commanders, Delegation groups and held commands).
        set(SIMCLI_SNAPSHOT_CHECK ${CMAKE_CURRENT_SOURCE_DIR}/tests/simcli_snapshot_check.cmake)
        add_test(NAME simcli_snapshot_battle COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|4800|--advance-to|512,520|--smoke-at|600" -DAT=1500
            -P ${SIMCLI_SNAPSHOT_CHECK})
        add_test(NAME simcli_snapshot_village COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--village|2|--ticks|9600" -DAT=5000 -P ${SIMCLI_SNAPSHOT_CHECK})
        add_test(NAME simcli_snapshot_delegate COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|6000|--ai|1|--delegate|0:1,2,4,6:village" -DAT=2410
            -P ${SIMCLI_SNAPSHOT_CHECK})
        # Crossing (#1255, crossing.md 4.3, 9): with no orders nobody moves, so W1 dies of wounds at 2:00 (tick
        # 2,400), W2 and W3 at 6:00, and EDP wins wounded_lost on tick 7,200. A save loaded back at tick 3,000
        # (W1 lost, the rest pending) ends on the same hash after the end. No commander runs for it.
        set(SIMCLI_CROSSING_ARGS "${SIMCLI_MAP01_ARGS}|--scenario|crossing")
        add_test(NAME simcli_crossing COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|18000" -DEXPECT_EXIT=0
            "-DEXPECT=crossing won player 1 reason wounded_lost tick 7200 wounded W1:lost@2400 W2:lost@7200 W3:lost@7200 W4:pending vehicles 3:enroute"
            -P ${SIMCLI_CHECK})
        add_test(NAME simcli_snapshot_crossing COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|8000" -DAT=3000 -P ${SIMCLI_SNAPSHOT_CHECK})
        add_test(NAME simcli_crossing_rejects_ai COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|1|--ai|1" -DEXPECT_EXIT=2
            "-DEXPECT=a crossing scenario runs no commander" -P ${SIMCLI_CHECK})
        # --orders (#1318): the two example plans print their documented outcome; bad input exits 2 before
        # anything runs; the plan's player survives a save game; --trace reads carried and aboard wounded.
        set(SIMCLI_PLANS ${CMAKE_CURRENT_SOURCE_DIR}/tests/plans)
        add_test(NAME simcli_orders_way_round COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|18000|--orders|${SIMCLI_PLANS}/the_way_round.json" -DEXPECT_EXIT=0
            "-DEXPECT=crossing won player 0 reason crossed tick 3926 wounded W1:lost@2400 W2:treated@3926 W3:treated@3926 W4:treated@3926 vehicles 3:across"
            -P ${SIMCLI_CHECK})
        add_test(NAME simcli_orders_smoke_the_lane COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|18000|--orders|${SIMCLI_PLANS}/smoke_the_lane.json" -DEXPECT_EXIT=0
            "-DEXPECT=smoke 5 dropped 0\n.*crossing won player 0 reason crossed tick 2155 wounded W1:treated@2155 W2:treated@2155 W3:treated@2155 W4:treated@2155 vehicles 3:across"
            -P ${SIMCLI_CHECK})
        add_test(NAME simcli_orders_rejects_entry COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|100|--orders|${CMAKE_CURRENT_SOURCE_DIR}/tests/orders_bad.json" -DEXPECT_EXIT=2
            "-DEXPECT=--orders [^\n]*orders_bad.json: orders\\[1\\].order: unknown order 'smok'" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_orders_rejects_tick COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|1000|--orders|${SIMCLI_PLANS}/the_way_round.json" -DEXPECT_EXIT=2
            "-DEXPECT=orders\\[2\\].tick: tick 1200 is outside the run \\(0 to 999, --ticks 1000\\)" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_orders_needs_scenario COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--ticks|1|--orders|${SIMCLI_PLANS}/the_way_round.json" -DEXPECT_EXIT=2
            "-DEXPECT=--orders needs --map-file and --scenario" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_snapshot_orders COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|4500|--orders|${SIMCLI_PLANS}/the_way_round.json" -DAT=1500
            -P ${SIMCLI_SNAPSHOT_CHECK})
        add_test(NAME simcli_orders_trace COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_CROSSING_ARGS}|--ticks|1201|--trace|1100|--orders|${SIMCLI_PLANS}/the_way_round.json" -DEXPECT_EXIT=0
            "-DEXPECT=trace 1100 p0 s0 at [0-9.]+,[0-9.]+ alive 5/9 supp 0 wounded 4 carried 0 aboard 4\ntrace 1100 p0 s1 [^\n]*\ntrace 1100 p0 s2 [^\n]*\ntrace 1100 p0 s3 at [0-9.]+,[0-9.]+ alive 1/1 supp 0 wounded 0 carried 0 aboard 0 passengers 9 \\(wounded 4\\)\ntrace 1100 p1 s4 "
            -P ${SIMCLI_CHECK})
        # --showcase-stats (#1353, showcase.md 4): the showcase fight on seed 1, AI against AI, prints this line, and
        # the flag leaves the final hash alone. It pins the tool, not the balance: any sim change may move the
        # numbers, so update them together with the reference hashes.
        add_test(NAME simcli_showcase_stats COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--scenario|showcase|--ai|0,1|--ticks|12000"
            "-DEXPECT=showcase hole 938 storey 1915 ko -1 fire 780 both_windows 24 cover 2320 cover2 2360 cover_squads 4 smoke 1221 wreck_men 0 attacker 0"
            -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/simcli_showcase_check.cmake)
        add_test(NAME simcli_showcase_stats_needs_scenario COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--ticks|1|--showcase-stats|1" -DEXPECT_EXIT=2
            "-DEXPECT=--showcase-stats needs --map-file and a --scenario" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_showcase_stats_rejects_value COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--showcase-stats|yes" -DEXPECT_EXIT=2
            "-DEXPECT=--showcase-stats yes: need 0 or 1" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_smoke_needs_advance COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--smoke-at|600" -DEXPECT_EXIT=2
            "-DEXPECT=--smoke-at needs --advance-to" -P ${SIMCLI_CHECK})
        # T-AI-2 on seed 1 through simcli (#207, opponent-ai.md 13): the EDP commander against a passive ADC takes
        # the village (about 7,400 ticks). Bad --ai lists and levels exit 2.
        add_test(NAME simcli_ai COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|9000|--ai|1|--passive|0" -DEXPECT_EXIT=0
            "-DEXPECT=ai points village:1@[0-9]+" -P ${SIMCLI_CHECK})
        foreach(bad 0,0 x 1, 256)
            add_test(NAME simcli_ai_rejects_${bad} COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
                "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--ai|${bad}" -DEXPECT_EXIT=2
                "-DEXPECT=--ai [^\n]*: need --data and P or P,P" -P ${SIMCLI_CHECK})
        endforeach()
        add_test(NAME simcli_ai_level_rejects COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--ai|1|--ai-level|hard" -DEXPECT_EXIT=2
            "-DEXPECT=--ai-level hard: no such level" -P ${SIMCLI_CHECK})
        # Delegation (#317, delegation.md 8): ADC hands squads 1, 2, 4 and 6 to group A1 with Take(village)
        # against the EDP commander. A bad point, a bad list or a player also in --ai exits 2, and the message
        # names the check that failed (#350).
        add_test(NAME simcli_delegate COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|200|--ai|1|--delegate|0:1,2,4,6:village" -DEXPECT_EXIT=0
            "-DEXPECT=delegate 0: g1@1 groups 1 hash [0-9a-f]+" -P ${SIMCLI_CHECK})
        set(k 0)
        foreach(case "0:1:nowhere=no point 'nowhere' in the scenario" "0::village=need P:S,S"
                     "1:1:village=player 1 is also in --ai" "0:1:village@x=need P:S,S" "0:1=need P:S,S")
            math(EXPR k "${k} + 1")
            string(FIND "${case}" "=" eq)
            string(SUBSTRING "${case}" 0 ${eq} bad)
            math(EXPR eq "${eq} + 1")
            string(SUBSTRING "${case}" ${eq} -1 why)
            add_test(NAME simcli_delegate_rejects_${k} COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
                "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--ai|1|--delegate|${bad}" -DEXPECT_EXIT=2
                "-DEXPECT=--delegate ${bad}: ${why}" -P ${SIMCLI_CHECK})
        endforeach()
        # No victory points: the plain map run has no scenario.
        add_test(NAME simcli_delegate_rejects_novictory COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP01_ARGS}|--ticks|1|--delegate|0:1:village"
            -DEXPECT_EXIT=2 "-DEXPECT=--delegate 0:1:village: need --scenario with victory points" -P ${SIMCLI_CHECK})
        foreach(bad 1024,520 512 -1,5 a,b)
            add_test(NAME simcli_advance_rejects_${bad} COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
                "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--advance-to|${bad}" -DEXPECT_EXIT=2
                "-DEXPECT=--advance-to [^\n]*: need X,Y" -P ${SIMCLI_CHECK})
        endforeach()
        # #938 (weather.md 12 T-WX-6): an unknown preset exits 2; a known one prints the schedule and runs.
        add_test(NAME simcli_weather_rejects_unknown COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|1|--weather|fogg" -DEXPECT_EXIT=2
            "-DEXPECT=--weather fogg: need --data and a combat_rules.json weather.presets key" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_weather_needs_data COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--ticks|1|--weather|fog|--formations|${CMAKE_CURRENT_SOURCE_DIR}/../data/formations.csv"
            -DEXPECT_EXIT=2 "-DEXPECT=--weather fog: need --data" -P ${SIMCLI_CHECK})
        add_test(NAME simcli_weather_fog COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--ticks|20|--weather|fog" -DEXPECT_EXIT=0
            "-DEXPECT=weather start fog changes 0" -P ${SIMCLI_CHECK})
        # A trailing option without its value is an error, not silently dropped.
        add_test(NAME simcli_option_needs_value COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=${SIMCLI_MAP_ARGS}|--advance-to" -DEXPECT_EXIT=2
            "-DEXPECT=option --advance-to needs a value" -P ${SIMCLI_CHECK})
        # #96: the World ignores spawns above its caps, so the benchmark flags are refused up front
        # (kMaxSquadSize 64; kMaxSquads and kMaxSoldiers 65,536).
        foreach(bad "--size|65" "--squads|65537" "--squads|2000|--size|64")
            string(REPLACE "|" "_" name "${bad}")
            add_test(NAME simcli_rejects_spawn_caps${name} COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
                "-DARGS=--seed|1|--ticks|1|${bad}" -DEXPECT_EXIT=2
                "-DEXPECT=--size is at most 64, --squads at most 65536" -P ${SIMCLI_CHECK})
        endforeach()
        add_test(NAME simcli_accepts_spawn_caps COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--ticks|1|--squads|1024|--size|64|--formations|${CMAKE_CURRENT_SOURCE_DIR}/../data/formations.csv"
            -DEXPECT_EXIT=0 "-DEXPECT=final hash" -P ${SIMCLI_CHECK})
        # #469: a run without --data reads its formation numbers from formations.csv; a missing file exits 1
        # before the run (the repository's file is the only source: simcore has no numbers of its own).
        add_test(NAME simcli_formations_missing COMMAND ${CMAKE_COMMAND} -DSIMCLI=$<TARGET_FILE:simcli>
            "-DARGS=--seed|1|--ticks|1|--formations|${CMAKE_CURRENT_BINARY_DIR}/no_such_formations.csv"
            -DEXPECT_EXIT=1 "-DEXPECT=cannot read" -P ${SIMCLI_CHECK})
    endif()
endif()
