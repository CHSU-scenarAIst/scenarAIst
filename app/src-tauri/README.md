# Desktop-приложение (Tauri 2)

Tauri упаковывает только React-интерфейс в нативное desktop-приложение. Python backend, модели и данные в этот дистрибутив не входят и должны запускаться отдельно. Окно интерфейса открывается независимо от backend; существующий экран подключения продолжает ожидать его доступности.

Для разработки и сборки требуются Rust stable и системные зависимости Tauri для целевой ОС. Инструкции: [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

Установка Tauri CLI:

```sh
cargo install tauri-cli --version "^2.0.0" --locked
```

Запуск desktop-приложения с Vite dev server:

```sh
npm run desktop:dev
```

Сборка установщика для текущей ОС:

```sh
npm run desktop:build
```

Tauri запускает Vite самостоятельно, но не запускает FastAPI. В режиме Tauri frontend обращается к backend по адресу `http://127.0.0.1:8000`; при обычной работе в браузере сохраняется относительный путь `/api` и Vite proxy. Сборка создаёт Linux DEB, Windows NSIS и macOS DMG. Подпись установщиков не настроена.
