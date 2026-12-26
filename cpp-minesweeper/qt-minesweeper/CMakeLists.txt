cmake_minimum_required(VERSION 3.16)
project(qt_minesweeper VERSION 2.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    add_compile_options(/W4 /utf-8)
else()
    add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(Qt6 COMPONENTS Widgets REQUIRED)

set(GAME_HEADERS game_logic.h console_style.h board_view.h minesweeper_widget.h)
add_executable(qt_minesweeper WIN32 main.cpp ${GAME_HEADERS})
target_link_libraries(qt_minesweeper PRIVATE Qt6::Widgets)

include(CTest)
if(BUILD_TESTING)
    set(TEST_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../tests")
    add_executable(game_logic_tests "${TEST_DIR}/game_logic_test.cpp" game_logic.h)
    add_test(NAME game_logic_tests COMMAND game_logic_tests)

    add_executable(qt_widgets_tests "${TEST_DIR}/qt_widgets_test.cpp" ${GAME_HEADERS})
    target_include_directories(qt_widgets_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
    target_link_libraries(qt_widgets_tests PRIVATE Qt6::Widgets)
    add_test(NAME qt_widgets_tests COMMAND qt_widgets_tests)
    set_tests_properties(qt_widgets_tests PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    add_test(NAME qt_widgets_tests_hidpi COMMAND qt_widgets_tests)
    set_tests_properties(qt_widgets_tests_hidpi PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_SCALE_FACTOR=1.5")
endif()
