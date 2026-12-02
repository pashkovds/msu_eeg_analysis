# Установка

Нужен Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[openephys,dev]"
```

`openephys` нужен только для живых Record Node. Юнит-тесты и `eeg-analysis demo` обходятся без него: они строят MNE `RawArray`.

## Данные

Сырые сессии лежат в S3. Скопируйте `.env.example` в `.env` и заполните endpoint, бакет и ключи. Эти значения в git не хранятся.

```
S3_ENDPOINT_URL=
S3_BUCKET=
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
```

Сессия с префиксом `setup415_v2510/2026-09-21_12-41-10` после скачивания оказывается в `data/cache/setup415_v2510/2026-09-21_12-41-10/`. Повторный прогон ту же папку не качает.

Если S3 недоступен, можно положить Record Node руками в эту же иерархию и запускать `run` без ключей.

## Matplotlib

Код графиков включает backend `Agg`, так что пакетный прогон не открывает окна. Для интерактивного просмотра используйте ноутбуки в `notebooks/`.
