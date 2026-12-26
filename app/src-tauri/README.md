# Desktop-приложение

Desktop-оболочка упаковывает интерфейс в нативное окно. Backend, модели и данные в этот дистрибутив не входят и должны запускаться отдельно. Desktop-приложение не управляет запуском или завершением backend.

Для разработки и сборки требуются Node.js версии из корневого `package.json`, Rust stable и системные зависимости целевой ОС. Инструкции: [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

Установите CLI:

```sh
cargo install tauri-cli --version "^2.0.0" --locked
sudo apt update && sudo apt install -y libwebkit2gtk-4.1-dev libjavascriptcoregtk-4.1-dev libsoup-3.0-dev librsvg2-dev libayatana-appindicator3-dev libxdo-dev libssl-dev
```

Запуск desktop-приложения:

```sh
npm run desktop:dev
```

Сборка установщика для текущей ОС:

```sh
npm run desktop:build
```

Команды запускаются из корня репозитория. Оболочка самостоятельно запускает dev server или собирает frontend, но не запускает backend. Перед генерацией сценариев backend должен быть отдельно запущен командой `npm run back` или `uv run scenaraist`.

Иконки оболочки находятся в `icons/`: `icon.svg` — исходник, `icon.png` используется Tauri для окна и Linux, `icon.ico` — для Windows.

Для Linux настроена цель DEB, для Windows — NSIS. Release workflow собирает Linux и Windows; macOS в текущую release matrix не входит. Portable-сборка отдельно не настроена.

Спецификация desktop-оболочки и её сборки находится в [SPECS.yaml](SPECS.yaml).
