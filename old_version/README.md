# Архив исходных ноутбуков

Черновые Jupyter-ноутбуки, из которых собран пакет в корне репозитория. Для новой обработки используйте `python -m eeg_analysis`.

| Ноутбук | Что внутри | Соответствующий код |
| --- | --- | --- |
| `code/new_electrodes.ipynb` | RMS / шум / SNR по графеновым пластинам | `pipelines/new_electrodes.py` |
| `code/Y_n_o_electro_new.ipynb` | дипломный черновик: молодые vs старые | `pipelines/age_groups.py` |
| `code/y_n_o_fem.ipynb` | QC каналов, виджет GOOD/BAD, Welch PSD | `pipelines/females.py` |

Ключи S3 из ячеек убраны: клиент читает `S3_*` из окружения. Если ноутбук открываете отдельно, нужен тот же `.env`, что и у пакета.
