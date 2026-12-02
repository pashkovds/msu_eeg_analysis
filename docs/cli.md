# Команды

Точка входа: `eeg-analysis` или `python -m eeg_analysis`.

## plan

Печатает, сколько строк в каждом каталоге, какие записи пойдут в работу и какие пропущены из-за пустого пути.

```bash
python -m eeg_analysis plan
python -m eeg_analysis plan --analysis females
```

## run

```bash
python -m eeg_analysis run --analysis all
python -m eeg_analysis run --analysis new-electrodes --limit 1
python -m eeg_analysis run --analysis age-groups --synthetic
python -m eeg_analysis run --analysis females --drop-cache
```

| Флаг | Смысл |
| --- | --- |
| `--analysis` | `all`, `new-electrodes`, `age-groups`, `females` |
| `--limit N` | первые N записей каталога |
| `--synthetic` | не читать Open Ephys, сгенерировать 17 каналов |
| `--drop-cache` | удалить сессию из `data/cache/` после расчёта |

Без `--synthetic` нужны либо ключи S3, либо уже лежащие в кэше папки.

## demo

То же, что `run --analysis all --synthetic`. Пишет пример графиков в `outputs/`.

## Из кода

```python
from eeg_analysis.config import load_config
from eeg_analysis.pipelines import NewElectrodesPipeline

cfg = load_config("configs/new_electrodes.yaml")
pipe = NewElectrodesPipeline(cfg, synthetic=True)
results = pipe.run(limit=2)
```
