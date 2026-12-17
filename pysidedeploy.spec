[app]
title = scenarAIst
project_dir = ./
input_file = src/__main__.py
exec_directory = ./build/
project_file =
icon =

[python]
python_path = python
packages = nuitka,ordered_set,zstandard
android_packages =

[qt]
qml_files = src/ui/qml/Main.qml,src/ui/qml/components/AgentResponse.qml,src/ui/qml/components/HotkeyBar.qml,src/ui/qml/components/Localization.qml,src/ui/qml/components/StatusBar.qml,src/ui/qml/components/UserQueries.qml
excluded_qml_plugins =
wheel_pyside =
wheel_shiboken =

[nuitka]
extra_args = --noinclude-qt-translations --windows-console-mode=disable --include-package=sentence_transformers --include-package=transformers --include-package=tokenizers --include-package=torch --include-package-data=sentence_transformers --include-package-data=transformers --include-data-dir=src/ui/qml=src/ui/qml
