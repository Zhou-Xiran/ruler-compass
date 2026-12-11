cmake_minimum_required(VERSION 3.10)
project(ruler_compass VERSION 0.1.0 LANGUAGES NONE)

set(CMAKE_INSTALL_LIBDIR "lib" CACHE PATH "Object code libraries")
include(GNUInstallDirs)

# 安装可执行脚本：ruler_compass.py → bin/ruler-compass（自动加可执行位）
install(PROGRAMS ruler_compass.py
        DESTINATION ${CMAKE_INSTALL_BINDIR}
        RENAME ruler-compass)

# 桌面入口
install(FILES data/ruler-compass.desktop
        DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)

# 图标（可缩放 SVG，放进 hicolor 主题）
install(FILES data/icons/ruler-compass.svg
        DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)

# 文档（可选）
install(FILES README.md
        DESTINATION ${CMAKE_INSTALL_DOCDIR})
