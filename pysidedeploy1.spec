[app]
title = scenarAIst
project_dir = .
input_file = src
exec_directory = build
project_file =
icon = /home/grish/Documents/scenarAIst/.venv/lib/python3.14/site-packages/PySide6/scripts/deploy_lib/pyside_icon.jpg

[python]
packages = nuitka,ordered_set,zstandard
android_packages =
python_path = /home/grish/Documents/scenarAIst/.venv/bin/python

[qt]
qml_files = src/ui/qml/Main.qml,src/ui/qml/components/AgentResponse.qml,src/ui/qml/components/HotkeyBar.qml,src/ui/qml/components/Localization.qml,src/ui/qml/components/StatusBar.qml,src/ui/qml/components/UserQueries.qml
excluded_qml_plugins = QtCharts,QtSensors,QtWebEngine
wheel_pyside =
wheel_shiboken =
modules = Core,DBus,Gui,Network,Qml,Widgets
plugins = qml,accessiblebridge,egldeviceintegrations,generic,iconengines,imageformats,networkaccess,networkinformation,platforminputcontexts,platforms,platforms/darwin,platformthemes,qmllint,qmltooling,styles,tls,wayland-decoration-client,wayland-graphics-integration-client,wayland-shell-integration,xcbglintegrations

[nuitka]
extra_args = --output-filename=scenarAIst --python-flag=-m --noinclude-qt-translations --windows-console-mode=disable --include-data-dir=src/ui/qml=src/ui/qml --nofollow-import-to=src.agent.embeddings --nofollow-import-to=langsmith.testing --include-package=langchain_core --include-package=langsmith --include-package=langchain --include-package=langgraph --noinclude-dlls=libQt6Charts* --noinclude-dlls=libQt6Sensors* --noinclude-dlls=libQt6WebEngine* --noinclude-dlls=libQt6Multimedia* --noinclude-dlls=libQt63D* --noinclude-dlls=libQt6Pdf* --noinclude-dlls=*/qml/QtQuickEffectMaker/* --noinclude-pytest-mode=nofollow --noinclude-setuptools-mode=nofollow
mode = standalone
; mode = onefile
