# Примеры конфигурации

Скопируйте подходящий файл в корень проекта под именем `config.yaml`.

| Файл | Провайдер эмбеддингов | Установка |
| --- | --- | --- |
| `config.sentence-transformers.yaml` | Локальная `deepvk/USER2-small` на CPU. Поле `embeddings.provider` намеренно пропущено: наличие `collections` включает локальный backend. | `uv sync --extra local-embeddings` |
| `config.openai.yaml` | OpenAI-совместимый API. | `uv sync` |

Значения API endpoint, моделей и ключей в примере OpenAI нужно заменить на параметры выбранного сервиса.
