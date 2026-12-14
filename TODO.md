# TODO — Уязвимости и критические точки

## P0 — Критические (сломано / потеря данных)

### 1. `invokes_count` всегда сбрасывается в 1

**Файл:** `src/agent/agent.py` — `_chat_node`, `_retrieve_node`

```python
# _chat_node и _retrieve_node всегда возвращают "invokes_count": 1
# LangGraph operator.add суммирует, но всегда +1 к предыдущему значению
# Если invokes_count был 0 → станет 1, потом 2, потом 3...
# НО: в _chat_node hardcode "invokes_count": 1, а не актуальный count
```

**Проблема:** `invokes_count` используется для контроля `max_invokes`.
При каждом вызове `_chat_node` возвращает `{"invokes_count": 1}`, что при `operator.add`
даёт последовательность 1, 2, 3... — т.е. счётчик работает, НО в `_chat_node`
жестко закодировано `1`, а не `state.invokes_count + 1`. Если `invokes_count`
был 5, после chat_node он станет 6, а не 5+1=6 — вроде работает, НО если
`ToolNode` тоже инкрементирует, двойной инкремент ломает логику.

**Решение:** Возвращать актуальный счётчик:

```python
return {"invokes_count": state.invokes_count + 1, ...}
```

---

### 2. SQL-инъекция через имя таблицы в vec_db.py

**Файл:** `src/agent/vec_db.py` — `_update_meta_and_cleanup`

```python
self.conn.execute(f"DROP TABLE IF EXISTS {old_table_name}")
```

**Проблема:** `old_table_name` генерируется из имени папки + хеша.
Если пользователь создаст папку с SQL-спецсимволами (например, `test"; DROP TABLE collection_meta; --`),
это может привести к SQL-инъекции.

**Решение:** Использовать параметризованные запросы или валидировать имя таблицы:

```python
import re

if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$", table_name):
    raise ValueError(f"Invalid table name: {table_name}")
```

---

### 3. Нет обработки ошибок при чтении config.yaml

**Файл:** `src/agent/model.py` — `AgentModelBuilder.__init__`

```python
with Path("config.yaml").open(encoding="utf-8") as f:
    raw_cfg = yaml.safe_load(f)
```

**Проблема:** Если `config.yaml` отсутствует или повреждён — приложение падает
без понятного сообщения. Нет fallback-конфигурации.

**Решение:** Добавить проверку и информативную ошибку:

```python
cfg_path = Path("config.yaml")
if not cfg_path.exists():
    raise FileNotFoundError(
        f"Config file not found: {cfg_path}. Copy config.example.yaml to config.yaml and configure it."
    )
```

---

## P1 — Высокий риск (безопасность / данные)

### 4. `verify_ssl_certs=False` по умолчанию

**Файл:** `src/agent/model.py` — `CompletionConfig`

```python
verify_ssl_certs: bool = Field(default=False, ...)
```

**Проблема:** Отключение проверки SSL позволяет MITM-атаки.
Клиент может отправить API-ключ злоумышленнику.

**Решение:** `default=True`, документировать риск отключения.

---

### 5. Сохранение файлов без валидации пути

**Файл:** `src/ui/handler.py` — `save()`

```python
path_dir = Path(path)
file_path = path_dir / f"{name}.json"
path_dir.mkdir(parents=True, exist_ok=True)
```

**Проблема:** QML передаёт пустую строку как путь (`handler.save("", name, ...)`).
`Path("")` → `Path(".")` — файл сохраняется в CWD.
Также нет защиты от path traversal (`../../etc/passwd`).

**Решение:**

```python
file_path = (path_dir / f"{name}.json").resolve()
if not str(file_path).startswith(str(resolved_base)):
    raise ValueError("Path traversal detected")
```

---

### 6. Нет retry-логики для API-вызовов

**Файл:** `src/agent/agent.py` — `_chat_node`, `_retrieve_node`

**Проблема:** Любая transient-ошибка API (timeout, 503) = падение всего вызова агента.

**Решение:** Обернуть LLM-вызовы в `tenacity.retry` или LangChain retry wrapper.

---

### 7. Unrestricted file parsing через UnstructuredLoader

**Файл:** `src/agent/vec_db.py` — `_iter_docs`

```python
loader = UnstructuredLoader(file_path=str(file_path))
```

**Проблема:** `UnstructuredLoader` парсит любые файлы. Злоумышленник может загрузить
содержащий вредоносный payload файл (например, crafted PDF/DOCX), который
выполнит код при парсинге.

**Решение:** Валидировать типы файлов, использовать sandboxed парсинг,
ограничить размер файлов.

---

### 8. Memory leak: история сообщений не ограничена

**Файл:** `src/agent/schema.py` — `AgentState`

```python
messages: Annotated[list[AnyMessage], add_messages] = Field(...)
```

**Проблема:** `add_messages` accumulator растёт бесконечно.
При длинных диалогах или множественных tool-calls — OOM.

**Решение:** Использовать `MessagesState` из LangGraph с `max_messages` параметром
или добавить pruning в `_chat_node`:

```python
from langgraph.graph.message import add_messages, trim_messages

# или вручную:
messages = state.messages[-N:] if len(state.messages) > N else state.messages
```

---

## P2 — Средний риск (надёжность / UX)

### 9. Нет graceful degradation при недоступности LLM

**Файл:** `src/agent/agent.py` — `invoke()`

**Проблема:** Если LLM API недоступен — приложение падает с необработанным исключением.

**Решение:** Обернуть `self.agent.invoke()` в try/except, вернуть понятную ошибку.

---

### 10. Нет валидации `min_steps`

**Файл:** `src/ui/handler.py` — `createOne()`

```python
int(min_steps)  # может быть отрицательным
```

**Проблема:** Отрицательное `min_steps` ломает логику проверки полноты сценария.

**Решение:** `max(0, int(min_steps))` или валидация в QML.

---

### 11. SQLite connection с `check_same_thread=False`

**Файл:** `src/agent/vec_db.py` — `build()`

```python
self.conn = sqlite3.connect(database=self.db_path, check_same_thread=False)
```

**Проблема:** Непотребное поведение при параллельном доступе.

**Решение:** Использовать `threading.Lock` или подключить БД через отдельный поток.

---

### 12. Жёстко закодированный английский системный промпт

**Файл:** `src/agent/agent.py` — `SYSTEM_PROMPT`

**Проблема:** UI на русском, но системный промпт на английском.
Пользовательские инструкции также обрабатываются на английском.

**Решение:** Добавить поддержку локализованных промптов.

---

### 13. Нет backup при сохранении сценариев

**Файл:** `src/ui/handler.py` — `save()`

**Проблема:** При перезаписи файла старый сценарий безвозвратно теряется.

**Решение:** Делать `.bak` копию перед перезаписью.

---

### 14. Нет обработки ошибок в `_retrieve_node`

**Файл:** `src/agent/agent.py`

```python
docs = [doc for r in self._retrievers for doc in r.invoke(response.query)]
```

**Проблема:** Если retriever падает — падает весь агент.

**Решение:** Обернуть в try/except, логировать, продолжать без контекста.

---

### 15. Hardcoded path `"responses"` в QML

**Файл:** `src/ui/qml/Main.qml` — `onResponseReady`

```javascript
root.handler.save("responses", uid, root.currentResponse);
```

**Проблема:** Файлы сохраняются в CWD под относительным путём.
При запуске из другого каталога — файлы оказываются не там.

**Решение:** Использовать `QStandardPaths` или настраиваемый каталог.

---

## P3 — Низкий риск (улучшения)

### 16. Нет валидации `actions.yaml`

**Файл:** `src/agent/model.py`

**Проблема:** Некорректный YAML сломает сборку инструментов.

**Решение:** Валидация схемы при загрузке.

---

### 17. Нет логирования по умолчанию

**Файл:** `src/__main__.py`

**Проблема:** Без запуска через `scenaraist` (с логгером) — логи теряются.

**Решение:** Инициализировать базовый логгер при импорте `src`.

---

### 18. Нет graceful shutdown для Qt

**Файл:** `src/ui/handler.py` — `UserInterface.run()`

**Решение:** Подключить обработчик `aboutToQuit`, закрыть БД, сохранить состояние.

---

### 19. Нет кэширования LLM-ответов для детерминизма

**Файл:** `src/agent/agent.py`

**Проблема:** Для достижения 91% схожести нужен кэш ответов.

**Решение:** Добавить кэш по хешу запроса + параметров модели.

---

### 20. Нет проверки целостности сохранённых JSON

**Файл:** `src/ui/handler.py` — `readAsBackRequest()`

**Решение:** Обернуть `model_validate_json` в try/except.
