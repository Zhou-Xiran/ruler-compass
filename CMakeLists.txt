cmake_minimum_required(VERSION 3.10)
project(ruler_compass VERSION 1.6.0 LANGUAGES NONE)

# LANGUAGES NONE 时 CMake 不知道目标架构，显式给出 libdir
set(CMAKE_INSTALL_LIBDIR "lib" CACHE PATH "Object code libraries")
include(GNUInstallDirs)

# --- 依赖检查 ---
find_program(PYTHON3 NAMES python3)
if(NOT PYTHON3)
    message(FATAL_ERROR "未找到 python3。请先安装 Python 3（Ubuntu/Debian: sudo apt install python3）")
endif()
execute_process(
    COMMAND ${PYTHON3} -c "import tkinter"
    RESULT_VARIABLE _tk_result
    OUTPUT_QUIET ERROR_QUIET)
if(NOT _tk_result EQUAL 0)
    message(FATAL_ERROR "Python 3 缺少 tkinter。Ubuntu/Debian: sudo apt install python3-tk")
endif()

# --- 安装规则 ---
install(PROGRAMS ruler_compass.py
        DESTINATION ${CMAKE_INSTALL_BINDIR}
        RENAME ruler-compass)

# 桌面入口（文件名需与 AppStream id 一致）
install(FILES data/io.github.zhouxiran.ruler-compass.desktop
        DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)

# AppStream 元数据
install(FILES data/io.github.zhouxiran.ruler-compass.metainfo.xml
        DESTINATION ${CMAKE_INSTALL_DATADIR}/metainfo)

install(FILES data/icons/ruler-compass.svg
        DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)

install(FILES README.md
        DESTINATION ${CMAKE_INSTALL_DOCDIR})

# ======================================================================
# --- 新增：CPack 打包规则（供用户生成 .deb） ---
# ======================================================================
set(CPACK_GENERATOR "DEB")
set(CPACK_PACKAGE_NAME "ruler-compass")
set(CPACK_PACKAGE_VERSION ${PROJECT_VERSION})
set(CPACK_PACKAGE_DESCRIPTION_SUMMARY "Interactive ruler-and-compass construction tool")
set(CPACK_PACKAGE_CONTACT "Zhou Xiran <xiranzh@163.com>")
set(CPACK_DEBIAN_PACKAGE_MAINTAINER "Zhou Xiran <xiranzh@163.com>")

# 关键：声明运行时依赖。用户安装 .deb 时，apt 会自动检查并提示安装它们。
set(CPACK_DEBIAN_PACKAGE_DEPENDS "python3, python3-tk")

# 设置包名规范：小写
set(CPACK_DEBIAN_FILE_NAME DEB-DEFAULT)

include(CPack)
