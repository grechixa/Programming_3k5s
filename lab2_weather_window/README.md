# Weather Window

Weather Window подбирает интервалы для прогулки по пятидневному прогнозу OpenWeather. Можно задать длительность, минимальную температуру и допустимую вероятность осадков.

[Исходный код на GitHub](https://github.com/grechixa/Programming_3k5s/tree/main/lab2_weather_window)

## Установка

Требуется Python 3.10 или новее. У пакета нет сторонних зависимостей при использовании.

```shell
python -m pip install --index-url https://test.pypi.org/simple/ weather-window==0.1.0
```

## Прогноз для города

Создайте [ключ OpenWeather](https://home.openweathermap.org/api_keys) и задайте переменную окружения `OPENWEATHER_API_KEY`. Также можно передать ключ в `WeatherClient(api_key=...)`.

```python
from datetime import datetime, timedelta

from weather_window import WeatherClient, find_windows

forecast = WeatherClient().forecast("Saint Petersburg,RU")
if forecast:
    now = datetime.now(forecast[0].start.tzinfo)
    tomorrow = now.date() + timedelta(days=1)

    windows = find_windows(
        forecast,
        duration_hours=6,
        min_temp=10,
        max_precipitation_probability=0.2,
    )
    for window in windows:
        if window.start.date() == tomorrow and window.end.date() == tomorrow:
            print(f"{window.start:%d.%m %H:%M}–{window.end:%H:%M %z}")
```

`WeatherClient.forecast(city)` ищет город через OpenWeather Geocoding API, затем получает прогноз по координатам. Укажите код страны после запятой, чтобы уточнить поиск. Результат содержит трёхчасовые интервалы со смещением UTC из ответа сервиса. Метка прогноза служит концом интервала, а температура и вероятность осадков берутся из соответствующей записи OpenWeather. Ошибки сети, HTTP и отсутствие города передаются через `WeatherError`.

`find_windows(forecast, ...)` принимает готовый прогноз и работает без сети. Длительность должна быть положительным целым числом, кратным трём. Температура задаётся в °C, вероятность осадков — числом от 0 до 1. Оба порога включительные. Каждый трёхчасовой интервал внутри окна должен удовлетворять порогам. Если подходят несколько соседних стартов, окна в результате могут пересекаться. Список пуст, когда подходящих окон нет.

## Разработка

Команды запускаются из каталога проекта в виртуальном окружении.

```shell
python -m pip install -e ".[dev]"
python -m ruff check .
python -m mypy src
python -m pytest --cov=weather_window --cov-report=term-missing
python -m build
python -m twine check --strict dist/*
```

В тестах ответы OpenWeather подменяются, поэтому ключ и сеть не требуются.

## Пакеты для сравнения

| Проект | Что изучено | Что применено в Weather Window |
| --- | --- | --- |
| [requests](https://pypi.org/project/requests/) | Краткий пример импорта и использования, версия Python в метаданных, wheel и sdist | Пример публичного API, `requires-python`, обе формы дистрибутива |
| [yandex-weather-api](https://pypi.org/project/yandex-weather-api/) | Документация по ключу и вызовам погодного API, ссылка на GitHub | Инструкция для API-ключа и ссылка на исходники в описании и метаданных |
| [python-open-weather](https://github.com/pmk456/python-open-weather) | Код под `src/`, файл лицензии и конфигурация сборки | Структура `src/`, MIT и метаданные сборки в `pyproject.toml` |

При подготовке пакета использованы [инструкция Proglib](https://proglib.io/p/kak-opublikovat-svoyu-python-biblioteku-na-pypi-2020-01-28), [статья о кроссплатформенных проверках](https://habr.com/ru/articles/483512/) и [Python Packaging User Guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/).
