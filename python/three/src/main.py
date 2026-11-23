"""
Лабораторная работа 3. Анализ набора данных "German Credit Data".

Этот скрипт выполняет все этапы работы целиком и является «каноническим»
решением лабораторной. Его можно запустить одной командой:

    .venv/bin/python src/main.py     (из корня проекта pylab/)

Что делает скрипт (по порядку, соответствует разделам задания):
    1. Загрузка и подготовка данных  — чтение german.txt, именование столбцов,
                                       проверка целостности, обработка пропусков.
    2. Анализ данных                — описательные статистики числовых признаков,
                                       частоты категориальных признаков.
    3. Кодирование категориальных   — порядковое, бинарное и one-hot кодирование.
       признаков
    4. Корреляции и агрегации       — корреляционная матрица, группировки.
    5. Визуализация                 — гистограммы, boxplot, тепловая карта,
                                       bar-графики (PNG в outputs/figures).
    6. Работа с базой данных SQLite — создание БД, таблицы, вставка, SQL-запросы.

Все артефакты сохраняются в `outputs/`:
    - german_clean.pkl       — очищенный датафрейм с исходными A-кодами категорий;
    - german_encoded.pkl     — полностью числовой датафрейм после кодирования;
    - figures/*.png          — графики для отчёта;
    - german_credit.db       — база данных SQLite с обработанными данными;
    - report_summary.json    — сводка ключевых чисел, которую читает src/report.py
                               для генерации PDF-отчёта.
"""

from __future__ import annotations

import json
import os
import pickle
import sqlite3
from pathlib import Path

import matplotlib

# Без GUI: графики только сохраняются в файлы.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 60)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

# 0. Корень проекта и пути


def find_project_root(start: Path | None = None) -> Path:
    """Поднимаемся по дереву каталогов, пока не найдём папку с data/german.txt.

    Это позволяет запускать скрипт из любой точки внутри проекта (как из корня,
    так и из src/), а не только из строго определённого рабочего каталога.
    """
    start = start or Path.cwd()
    for candidate in [start, *start.parents]:
        if (candidate / "data" / "german.txt").exists():
            return candidate
    raise FileNotFoundError(
        "Не удалось найти data/german.txt выше текущего каталога. "
        "Запустите скрипт из дерева проекта pylab."
    )


ROOT = find_project_root()
os.chdir(ROOT)

DATA_DIR = ROOT / "data"
RAW_FILE = DATA_DIR / "german.txt"                 # исходные данные (символьные)
NUMERIC_FILE = DATA_DIR / "german_data_num.txt"    # эталонная числовая версия
OUT_DIR = ROOT / "outputs"
FIG_DIR = OUT_DIR / "figures"
DB_PATH = OUT_DIR / "german_credit.db"
SUMMARY_PATH = OUT_DIR / "report_summary.json"

# 1. Схема данных и константы

# Порядок столбцов — как в doc.txt (20 признаков + target).
COLUMNS: list[str] = [
    "checking_status", "duration", "credit_history", "purpose",
    "credit_amount", "savings_status", "employment", "installment_rate",
    "personal_status", "other_debtors", "residence_since", "property",
    "age", "other_installment_plans", "housing", "existing_credits",
    "job", "num_liable", "telephone", "foreign_worker", "target",
]

NUMERIC_COLS: list[str] = [
    "duration",
    "credit_amount",
    "installment_rate",
    "residence_since",
    "age",
    "existing_credits",
    "num_liable",
]

CATEGORICAL_COLS: list[str] = [
    c for c in COLUMNS if c not in NUMERIC_COLS and c != "target"
]

# target: 1=Good, 2=Bad -> 0=Good, 1=Bad.
TARGET_MAP: dict[int, int] = {1: 0, 2: 1}
TARGET_LABEL: dict[int, str] = {0: "Good", 1: "Bad"}

# 2. Кодирование категориальных признаков
ORDINAL_MAPS: dict[str, dict[str, int]] = {
    # A13 — лучший, A14 (нет счёта) — сентинел в конце шкалы.
    "checking_status": {"A13": 1, "A12": 2, "A11": 3, "A14": 4},
    "savings_status":  {"A64": 1, "A63": 2, "A62": 3, "A61": 4, "A65": 5},
    "employment":      {"A75": 1, "A74": 2, "A73": 3, "A72": 4, "A71": 5},
    "credit_history":  {"A30": 1, "A31": 2, "A32": 3, "A33": 4, "A34": 5},
    "job":             {"A174": 1, "A173": 2, "A172": 3, "A171": 4},
}

BINARY_MAPS: dict[str, dict[str, int]] = {
    "telephone":      {"A191": 0, "A192": 1},
    "foreign_worker": {"A201": 1, "A202": 0},
}

NOMINAL_COLS: list[str] = [
    "purpose",
    "personal_status",
    "other_debtors",
    "property",
    "other_installment_plans",
    "housing",
]

# Расшифровка A-кодов цели кредита (из doc.txt).
PURPOSE_LABELS: dict[str, str] = {
    "A40": "новый автомобиль",
    "A41": "подержанный автомобиль",
    "A42": "мебель/оборудование",
    "A43": "радио/ТВ",
    "A44": "бытовая техника",
    "A45": "ремонт",
    "A46": "образование",
    "A47": "отпуск (нет в данных)",
    "A48": "переподготовка",
    "A49": "бизнес",
    "A410": "прочее",
}

# Читаемые названия категориальных уровней (для подписей).
CATEGORY_LABELS: dict[str, dict[str, str]] = {
    "checking_status": {
        "A11": "счёт < 0 DM", "A12": "0…200 DM",
        "A13": "≥ 200 DM", "A14": "нет счёта",
    },
    "credit_history": {
        "A30": "нет кредитов/все выплачены", "A31": "выплачены в этом банке",
        "A32": "текущие платятся", "A33": "просрочка в прошлом",
        "A34": "критический счёт",
    },
    "purpose": PURPOSE_LABELS,
    "savings_status": {
        "A61": "< 100 DM", "A62": "100…500 DM", "A63": "500…1000 DM",
        "A64": "≥ 1000 DM", "A65": "нет данных",
    },
    "employment": {
        "A71": "безработный", "A72": "< 1 года", "A73": "1…4 года",
        "A74": "4…7 лет", "A75": "≥ 7 лет",
    },
    "personal_status": {
        "A91": "муж., разведён", "A92": "жен., разведена/замужем",
        "A93": "муж., холост", "A94": "муж., женат/вдовец",
        "A95": "жен., не замужем",
    },
    "other_debtors": {"A101": "нет", "A102": "созаёмщик", "A103": "поручитель"},
    "property": {
        "A121": "недвижимость", "A122": "накопит. договор/страховка",
        "A123": "авто/иное", "A124": "нет имущества",
    },
    "other_installment_plans": {"A141": "банк", "A142": "магазины", "A143": "нет"},
    "housing": {"A151": "аренда", "A152": "собственность", "A153": "бесплатно"},
    "job": {
        "A171": "безработный/неквалиф.", "A172": "неквалиф. резидент",
        "A173": "квалифицированный", "A174": "менеджмент",
    },
    "telephone": {"A191": "нет", "A192": "есть"},
    "foreign_worker": {"A201": "да", "A202": "нет"},
}


def decode_feature_name(name: str) -> str:
    """Переводит имя закодированного признака в читаемую подпись.

    Примеры:
        "purpose_A43"    -> "purpose: радио/ТВ (A43)"
        "housing_A152"   -> "housing: собственность (A152)"
        "credit_amount"  -> "credit_amount"   (числовой признак без изменений)
        "credit_history" -> "credit_history"  (порядковый признак без изменений)
    """
    # Отделяем A-код справа: "<признак>_<A-код>".
    prefix, sep, code = name.rpartition("_")
    if sep and prefix in CATEGORY_LABELS and code.startswith("A"):
        label = CATEGORY_LABELS[prefix].get(code, code)
        return f"{prefix}: {label} ({code})"
    return name

# 3. Вспомогательные функции


def banner(title: str) -> None:
    """Печатает крупный заголовок раздела — так консольный вывод легче читать."""
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def sub(title: str) -> None:
    """Печатает подзаголовок внутри раздела."""
    print("\n" + "-" * 78)
    print(title)
    print("-" * 78)


# 4. Этап 1. Загрузка и подготовка


def load_raw_data() -> pd.DataFrame:
    """Читает german.txt и возвращает датафрейм с именованными столбцами.

    Файл german.txt:
      * значения разделены пробелами (одним или несколькими);
      * заголовка нет, поэтому имена столбцов передаём явно через `names=COLUMNS`.
    """
    df = pd.read_csv(RAW_FILE, sep=r"\s+", header=None, names=COLUMNS)
    print(f"Загружено: {df.shape[0]} строк × {df.shape[1]} столбцов")
    return df


def validate_data(df: pd.DataFrame) -> None:
    """Проверяет базовые инварианты данных и «падает» при их нарушении.

    Утверждения (assert) защищают от:
      * смещения столбцов (неверная ширина файла);
      * молчаливого приведения типов;
      * неожиданных значений целевой переменной.
    """
    assert df.shape == (1000, 21), f"Ожидалось (1000, 21), получено {df.shape}"
    assert df.isna().sum().sum() == 0, "Обнаружены пропущенные значения"
    assert set(df["target"].unique()) == {1, 2}, "Некорректные значения target"

    for col in NUMERIC_COLS:
        assert pd.api.types.is_integer_dtype(df[col]), f"{col}: {df[col].dtype}"
    for col in CATEGORICAL_COLS:
        assert pd.api.types.is_string_dtype(df[col]), f"{col}: {df[col].dtype}"

    print("[OK] Форма, пропуски, типы и значения target прошли проверку")


def cross_check_with_numeric_file(df: pd.DataFrame) -> None:
    """Сверяет нашу загрузку с эталонным числовым файлом german_data_num.txt.

    Файл german_data_num.txt содержит те же 1000 строк в том же порядке, но в
    числовом виде; его последний столбец — по-прежнему target (1/2). Если наша
    последовательность target совпала — значит, парсер отработал корректно.
    Это бесплатная и независимая проверка правильности загрузки.
    """
    num = pd.read_csv(NUMERIC_FILE, sep=r"\s+", header=None)
    assert num.shape[0] == df.shape[0], "Разное число строк"
    assert (num.iloc[:, -1].to_numpy() == df["target"].to_numpy()).all(), (
        "Последовательность target не совпадает с german_data_num.txt"
    )
    print(f"[OK] target совпадает с german_data_num.txt ({num.shape[0]} строк)")


def map_target(df: pd.DataFrame) -> pd.DataFrame:
    """Переводит целевую переменную в 0/1 и добавляет читаемую метку.

    Исходно target = 1 (Good) / 2 (Bad). Переводим в 0 (Good) / 1 (Bad) —
    стандартное бинарное представление, удобное для статистики и корреляций.
    Исходный смысл сохраняем в отдельном столбце target_label.
    """
    df["target"] = df["target"].map(TARGET_MAP).astype("int8")
    df["target_label"] = df["target"].map(TARGET_LABEL).astype("category")
    return df


def handle_missing_values(df: pd.DataFrame) -> None:
    """Обрабатывает пропущенные значения.

    В german.txt пропусков нет (это подтверждается проверкой выше), поэтому
    здесь мы лишь фиксируем факт и описываем стратегию, которую применили бы
    при их наличии:
      * числовые признаки — заполнили бы медианой (устойчива к выбросам);
      * категориальные    — заполнили бы модой (наиболее частой категорией).
    Такой подход описан и в методических рекомендациях к работе.
    """
    total_missing = int(df.isna().sum().sum())
    print(f"Пропущенных значений: {total_missing}")
    if total_missing == 0:
        print("Заполнение не требуется. Стратегия (на случай пропусков): "
              "медиана для числовых, мода для категориальных.")
        return

    for col in NUMERIC_COLS:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].median())
    for col in CATEGORICAL_COLS:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].mode()[0])
    print("[OK] Пропуски заполнены (медиана/мода)")

# 5. Этап 2. Анализ данных


def analyze_numeric(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Считает описательные статистики числовых признаков.

    Возвращает:
      * num_stats  — таблица со статистиками (count, mean, std, min, квартили,
                     max, а также добавленные нами median, IQR, skewness, kurtosis);
      * outliers   — серия с числом выбросов по правилу 1.5×IQR для каждого признака.

    Для сильно скошенных признаков (credit_amount, duration) среднее завышено,
    поэтому в отчёте всегда приводим медиану рядом со средним.
    """
    num_stats = df[NUMERIC_COLS].describe().T
    num_stats["median"] = df[NUMERIC_COLS].median()
    num_stats["IQR"] = df[NUMERIC_COLS].quantile(0.75) - df[NUMERIC_COLS].quantile(0.25)
    num_stats["skewness"] = df[NUMERIC_COLS].skew()
    num_stats["kurtosis"] = df[NUMERIC_COLS].kurtosis()

    outliers = pd.Series(
        {col: _iqr_outlier_count(df[col]) for col in NUMERIC_COLS},
        name="outliers (1.5×IQR)",
    )
    return num_stats, outliers


def _iqr_outlier_count(series: pd.Series, k: float = 1.5) -> int:
    """Число выбросов в серии по классическому правилу Тьюки (1.5×IQR)."""
    q1, q3 = series.quantile([0.25, 0.75])
    iqr = q3 - q1
    low, high = q1 - k * iqr, q3 + k * iqr
    return int(((series < low) | (series > high)).sum())


def analyze_categorical(df: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], dict[str, dict]]:
    """Считает частоты категориальных признаков и находит редкие уровни.

    Возвращает:
      * freq_tables — словарь {признак: таблица count/pct_%};
      * rare_levels — словарь {признак: {уровень: доля_%}} только для уровней
                      с долей меньше 5%. Такие уровни малоинформативны и требуют
                      осторожной интерпретации.
    """
    freq_tables: dict[str, pd.DataFrame] = {}
    rare_levels: dict[str, dict] = {}

    for col in CATEGORICAL_COLS:
        counts = df[col].value_counts()
        pct = (counts / len(df) * 100).round(1)
        freq_tables[col] = pd.DataFrame({"count": counts, "pct_%": pct})

        share = df[col].value_counts(normalize=True) * 100
        rare = share[share < 5].round(2)
        if not rare.empty:
            rare_levels[col] = rare.to_dict()

    return freq_tables, rare_levels

# 6. Этап 3. Кодирование признаков


def encode_features(df: pd.DataFrame) -> pd.DataFrame:
    """Кодирует категориальные признаки в числовой формат.

    Шаги:
      1. Порядковые признаки кодируем по словарям ORDINAL_MAPS (int8).
      2. Бинарные признаки кодируем по BINARY_MAPS (int8).
      3. Номинальные признаки раскладываем в dummy-столбцы через pd.get_dummies.
         Используем drop_first=False, чтобы каждый уровень был представлен явной
         колонкой — так проще читать корреляции. (Для регрессии следовало бы
         поставить drop_first=True, чтобы избежать идеальной мультиколлинеарности.)

    Возвращает полностью числовой датафрейм df_enc (кроме столбца target_label).
    """
    df_enc = df.copy()

    for col, mapping in ORDINAL_MAPS.items():
        df_enc[col] = df_enc[col].map(mapping).astype("int8")
    for col, mapping in BINARY_MAPS.items():
        df_enc[col] = df_enc[col].map(mapping).astype("int8")

    for col in [*ORDINAL_MAPS, *BINARY_MAPS]:
        assert df_enc[col].notna().all(), f"Незакодированная категория в {col}"

    df_enc = pd.get_dummies(df_enc, columns=NOMINAL_COLS, drop_first=False, dtype="int8")

    assert df_enc.isna().sum().sum() == 0, "Появились NaN после кодирования"
    assert all(
        pd.api.types.is_numeric_dtype(df_enc[c])
        for c in df_enc.columns
        if c != "target_label"
    ), "После кодирования есть нечисловые столбцы"

    print(f"[OK] Кодирование завершено: df_enc shape = {df_enc.shape}")
    return df_enc


def feature_target_correlations(df_enc: pd.DataFrame) -> pd.Series:
    """Считает корреляцию Пирсона каждого признака с target (1 = Bad).

    Берём только числовые столбцы закодированного датафрейма и сортируем по
    модулю корреляции по убыванию — так видно, какие признаки сильнее всего
    связаны с «плохим» статусом кредита.
    """
    numeric = df_enc.select_dtypes(include=[np.number]).drop(columns=["target"])
    corr = numeric.corrwith(df_enc["target"])
    return corr.reindex(corr.abs().sort_values(ascending=False).index)

# 7. Этап 4. Корреляции и агрегации


def numeric_correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Строит корреляционную матрицу числовых признаков (включая target).

    target здесь — числовой 0/1, поэтому его тоже можно включить в матрицу:
    корреляция с target показывает направление линейной связи с «плохим» статусом.
    """
    cols = [*NUMERIC_COLS, "target"]
    return df[cols].corr(numeric_only=True)


def aggregate_groups(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Считает ключевые группировки и агрегаты.

    Возвращает словарь с датафреймами:
      * bad_rate_checking_status — доля Bad по статусу счёта;
      * bad_rate_credit_history  — доля Bad по кредитной истории;
      * bad_rate_purpose         — доля Bad по целям кредита;
      * avg_credit_by_purpose    — средний/медианный кредит по целям;
      * avg_credit_by_target     — средний/медианный кредит по статусу;
      * bad_rate_age_group       — доля Bad по возрастным группам;
      * duration_by_target       — статистики срока кредита по статусу.
    """
    def _bad_rate_table(col: str) -> pd.DataFrame:
        grouped = df.groupby(col, observed=False)["target"]
        return pd.DataFrame({
            "n": grouped.count(),
            "bad_rate_%": grouped.mean().mul(100).round(2),
        })

    age_bins = [18, 25, 35, 45, 60, 80]
    age_labels = ["18-25", "26-35", "36-45", "46-60", "61+"]
    df = df.copy()
    df["age_group"] = pd.cut(df["age"], bins=age_bins, labels=age_labels)

    return {
        "bad_rate_checking_status": _bad_rate_table("checking_status"),
        "bad_rate_credit_history": _bad_rate_table("credit_history"),
        "bad_rate_purpose": _bad_rate_table("purpose"),
        "avg_credit_by_purpose": (
            df.groupby("purpose", observed=False)["credit_amount"]
            .agg(n="count", mean="mean", median="median").round(1)
        ),
        "avg_credit_by_target": (
            df.groupby("target_label", observed=False)["credit_amount"]
            .agg(n="count", mean="mean", median="median").round(1)
        ),
        "bad_rate_age_group": _bad_rate_table("age_group"),
        "duration_by_target": (
            df.groupby("target_label", observed=False)["duration"]
            .agg(n="count", mean="mean", median="median").round(1)
        ),
    }

# 8. Этап 5. Визуализация


def _setup_style() -> None:
    """Задаёт единый визуальный стиль всех графиков."""
    sns.set_theme(style="whitegrid", palette="muted", font_scale=1.05)
    plt.rcParams["figure.dpi"] = 120


def _save_figure(fig, name: str) -> None:
    """Сохраняет фигуру в outputs/figures/<name>.png."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = FIG_DIR / name
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] График сохранён: {path.relative_to(ROOT)}")


def plot_target_distribution(df: pd.DataFrame) -> None:
    """Гистограмма целевой переменной: баланс классов Good/Bad."""
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sns.countplot(
        data=df, x="target_label",
        hue="target_label", palette={"Good": "#4C72B0", "Bad": "#C44E52"},
        order=["Good", "Bad"], legend=False, ax=ax,
    )
    ax.set_title("Распределение целевой переменной (статус кредита)")
    ax.set_xlabel("Статус")
    ax.set_ylabel("Число клиентов")
    for container in ax.containers:
        ax.bar_label(container)
    _save_figure(fig, "01_target_distribution.png")


def plot_histograms_numeric(df: pd.DataFrame) -> None:
    """Гистограммы всех 7 числовых признаков.

    Для непрерывных (duration, credit_amount, age) добавляем оценку плотности
    (KDE). Для малоразмерных дискретных (installment_rate, residence_since,
    existing_credits, num_liable) используем дискретные столбцы — обычная
    гистограмма по бинам здесь вводит в заблуждение.
    """
    continuous = ["duration", "credit_amount", "age"]
    discrete = ["installment_rate", "residence_since", "existing_credits", "num_liable"]

    fig, axes = plt.subplots(2, 4, figsize=(16, 8))
    axes = axes.ravel()

    for i, col in enumerate(NUMERIC_COLS):
        ax = axes[i]
        if col in continuous:
            sns.histplot(df[col], kde=True, ax=ax, color="#4C72B0")
        else:
            sns.histplot(df[col], discrete=True, ax=ax, color="#4C72B0",
                         shrink=0.9)
        ax.set_title(col)
        ax.set_xlabel("")
    axes[-1].axis("off")  # последняя ячейка сетки 2×4 пустая
    fig.suptitle("Гистограммы числовых признаков", fontsize=15)
    _save_figure(fig, "02_histograms_numeric.png")


def plot_boxplots_numeric(df: pd.DataFrame) -> None:
    """Boxplot всех 7 числовых признаков — визуализация разброса и выбросов.

    Boxplot показывает медиану, квартили и «усы», а отдельными точками —
    выбросы. Хорошо видно сильную правую асимметрию credit_amount и duration.
    """
    fig, axes = plt.subplots(2, 4, figsize=(16, 8))
    axes = axes.ravel()

    for i, col in enumerate(NUMERIC_COLS):
        ax = axes[i]
        sns.boxplot(y=df[col], ax=ax, color="#55A868", width=0.5)
        ax.set_title(col)
        ax.set_ylabel("")
    axes[-1].axis("off")
    fig.suptitle("Boxplot числовых признаков (выбросы по 1.5×IQR)", fontsize=15)
    _save_figure(fig, "03_boxplots_numeric.png")


def plot_correlation_heatmap(corr: pd.DataFrame) -> None:
    """Тепловая карта корреляционной матрицы числовых признаков."""
    fig, ax = plt.subplots(figsize=(10, 8))
    mask = np.triu(np.ones_like(corr, dtype=bool))  # верхнюю половину скрываем
    sns.heatmap(
        corr, mask=mask, annot=True, fmt=".2f", cmap="coolwarm",
        center=0, square=True, linewidths=0.5, cbar_kws={"shrink": 0.8}, ax=ax,
    )
    ax.set_title("Корреляционная матрица числовых признаков", fontsize=14)
    _save_figure(fig, "04_correlation_heatmap.png")


def plot_feature_target_correlation(corr: pd.Series, top_n: int = 15) -> None:
    """Горизонтальный bar-график корреляции признаков с target (1 = Bad).

    Показывает top_n признаков по модулю корреляции — наглядная «карта важности».
    One-hot столбцы (purpose_A43 и т.п.) подписываем читаемыми названиями
    категорий через decode_feature_name.
    """
    top = corr.head(top_n).sort_values()  # сортируем по возрастанию для красоты
    labels = [decode_feature_name(name) for name in top.index]
    colors = ["#C44E52" if v < 0 else "#4C72B0" for v in top.values]

    fig, ax = plt.subplots(figsize=(10.5, 7))
    ax.barh(labels, top.values, color=colors)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("Корреляция признаков с target (1 = Bad)", fontsize=14)
    ax.set_xlabel("Коэффициент корреляции Пирсона")
    _save_figure(fig, "05_feature_target_correlation.png")

def plot_bad_rate_categoricals(df: pd.DataFrame) -> None:
    """Доля Bad по ключевым категориальным признакам (4 подграфика).

    Выбраны признаки, которые обычно считаются кредитными скоринг-факторами:
    статус счёта, кредитная история, занятость и сбережения. По оси Y — доля
    «плохих» заёмщиков в процентах, что напрямую отвечает на вопрос «у каких
    групп выше риск дефолта».
    """
    cols = ["checking_status", "credit_history", "employment", "savings_status"]
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.ravel()

    for i, col in enumerate(cols):
        ax = axes[i]
        rates = (
            df.groupby(col, observed=False)["target"].mean().mul(100)
            .sort_values(ascending=False)
        )
        sns.barplot(x=rates.index, y=rates.values, ax=ax, color="#C44E52")
        ax.set_title(f"Доля Bad по признаку «{col}»")
        ax.set_xlabel("")
        ax.set_ylabel("Bad, %")
        ax.axhline(y=30.0, color="black", linestyle="--", linewidth=0.8,
                   label="общий уровень 30%")
        ax.legend()
        for container in ax.containers:
            ax.bar_label(container, fmt="%.1f")

    fig.suptitle("Доля «плохих» заёмщиков по ключевым категориям", fontsize=15)
    _save_figure(fig, "06_bad_rate_categoricals.png")


def plot_credit_by_purpose(df: pd.DataFrame) -> None:
    """Средняя сумма кредита по целям кредитования.

    По оси Y подписываем цели понятными названиями (из data/doc.txt) вместе с
    исходным A-кодом — так график читается без отдельной таблицы-расшифровки.
    """
    agg = (
        df.groupby("purpose", observed=False)["credit_amount"]
        .mean().sort_values(ascending=True)
    )
    labels = [f"{PURPOSE_LABELS.get(code, code)} ({code})" for code in agg.index]
    fig, ax = plt.subplots(figsize=(11, 6.5))
    sns.barplot(x=agg.values, y=labels, ax=ax, color="#4C72B0")
    ax.set_title("Средняя сумма кредита по целям кредитования")
    ax.set_xlabel("Средний кредит, DM")
    ax.set_ylabel("Цель кредита")
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f")
    _save_figure(fig, "07_credit_by_purpose.png")


def plot_age_bad_rate(df: pd.DataFrame) -> None:
    """Доля Bad по возрастным группам — выявление возрастных закономерностей."""
    df = df.copy()
    df["age_group"] = pd.cut(
        df["age"], bins=[18, 25, 35, 45, 60, 80],
        labels=["18-25", "26-35", "36-45", "46-60", "61+"],
    )
    rates = (
        df.groupby("age_group", observed=False)["target"].mean().mul(100)
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=rates.index, y=rates.values, ax=ax, color="#55A868")
    ax.set_title("Доля «плохих» заёмщиков по возрастным группам")
    ax.set_xlabel("Возрастная группа")
    ax.set_ylabel("Bad, %")
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f")
    _save_figure(fig, "08_age_bad_rate.png")

# 9. Этап 6. Работа с SQLite
# Храним A-коды для читаемости SQL-запросов.


def sqlite_workflow(df: pd.DataFrame) -> list[dict]:
    """Создаёт БД, таблицу, вставляет данные и выполняет разнообразные запросы.

    Возвращает список словарей вида:
        {"title": заголовок, "sql": текст запроса, "result": строковое представление}.
    Этот список затем попадает в report_summary.json и в PDF-отчёт.
    """
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    create_sql = """
    CREATE TABLE credit_clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        checking_status TEXT, duration INTEGER, credit_history TEXT,
        purpose TEXT, credit_amount INTEGER, savings_status TEXT,
        employment TEXT, installment_rate INTEGER, personal_status TEXT,
        other_debtors TEXT, residence_since INTEGER, property TEXT,
        age INTEGER, other_installment_plans TEXT, housing TEXT,
        existing_credits INTEGER, job TEXT, num_liable INTEGER,
        telephone TEXT, foreign_worker TEXT, target INTEGER,
        target_label TEXT
    );
    """
    cur.execute(create_sql)
    conn.commit()

    # sqlite3 не принимает numpy-типы — приводим к нативным.
    insert_df = df.copy()
    for col in insert_df.columns:
        if pd.api.types.is_integer_dtype(insert_df[col]):
            insert_df[col] = insert_df[col].astype(int)
        elif pd.api.types.is_float_dtype(insert_df[col]):
            insert_df[col] = insert_df[col].astype(float)
        else:
            insert_df[col] = insert_df[col].astype(str)

    columns = insert_df.columns.tolist()
    placeholders = ", ".join(["?"] * len(columns))
    insert_sql = (
        f"INSERT INTO credit_clients ({', '.join(columns)}) "
        f"VALUES ({placeholders})"
    )
    rows = [tuple(r) for r in insert_df.itertuples(index=False, name=None)]
    cur.executemany(insert_sql, rows)
    conn.commit()
    print(f"[OK] Вставлено строк в БД: {len(rows)}")

    results = _run_sql_queries(conn)
    conn.close()
    print(f"[OK] База данных сохранена: {DB_PATH.relative_to(ROOT)}")
    return results


def _run_sql_queries(conn: sqlite3.Connection) -> list[dict]:
    """Выполняет набор SQL-запросов и возвращает их результаты списком.

    Набор запросов намеренно разнообразный: выборки, группировки, агрегаты,
    CASE WHEN, ORDER BY, LIMIT — чтобы показать разные возможности SQL.
    """
    queries = [
        (
            "Общая сводка по клиентам",
            """
            SELECT COUNT(*)                        AS total_clients,
                   SUM(CASE WHEN target = 1 THEN 1 ELSE 0 END) AS bad_clients,
                   ROUND(100.0 * AVG(target), 2)   AS bad_rate_pct
            FROM credit_clients;
            """,
        ),
        (
            "Средний кредит по статусу (Good/Bad)",
            """
            SELECT target_label,
                   COUNT(*)                      AS n,
                   ROUND(AVG(credit_amount), 2)  AS avg_credit,
                   ROUND(MIN(credit_amount), 2)  AS min_credit,
                   ROUND(MAX(credit_amount), 2)  AS max_credit
            FROM credit_clients
            GROUP BY target_label;
            """,
        ),
        (
            "Количество клиентов по целям кредита",
            """
            SELECT purpose, COUNT(*) AS n
            FROM credit_clients
            GROUP BY purpose
            ORDER BY n DESC;
            """,
        ),
        (
            "Средний кредит по целям кредитования",
            """
            SELECT purpose,
                   ROUND(AVG(credit_amount), 2) AS avg_credit,
                   COUNT(*)                     AS n
            FROM credit_clients
            GROUP BY purpose
            ORDER BY avg_credit DESC;
            """,
        ),
        (
            "Распределение по возрастным группам",
            """
            SELECT CASE
                     WHEN age < 26 THEN '18-25'
                     WHEN age < 36 THEN '26-35'
                     WHEN age < 46 THEN '36-45'
                     WHEN age < 61 THEN '46-60'
                     ELSE '61+' END              AS age_group,
                   COUNT(*)                      AS n,
                   ROUND(100.0 * AVG(target), 2) AS bad_rate_pct
            FROM credit_clients
            GROUP BY age_group
            ORDER BY age_group;
            """,
        ),
        (
            "Доля «плохих» по статусу расчётного счёта",
            """
            SELECT checking_status,
                   COUNT(*)                      AS n,
                   ROUND(100.0 * AVG(target), 2) AS bad_rate_pct
            FROM credit_clients
            GROUP BY checking_status
            ORDER BY bad_rate_pct DESC;
            """,
        ),
        (
            "Топ-10 самых крупных кредитов",
            """
            SELECT id, purpose, credit_amount, duration, target_label
            FROM credit_clients
            ORDER BY credit_amount DESC
            LIMIT 10;
            """,
        ),
        (
            "Средний срок кредита по занятости",
            """
            SELECT employment,
                   ROUND(AVG(duration), 2) AS avg_duration,
                   COUNT(*)                AS n
            FROM credit_clients
            GROUP BY employment
            ORDER BY avg_duration DESC;
            """,
        ),
    ]

    results: list[dict] = []
    for title, sql in queries:
        result_df = pd.read_sql_query(sql, conn)
        results.append({
            "title": title,
            "sql": sql.strip(),
            "result": result_df.to_string(index=False),
        })
    return results

# 10. Сохранение артефактов и сводки


def _df_to_table(df: pd.DataFrame, index_name: str = "feature") -> dict:
    """Превращает датафрейм в словарь {columns, rows} для JSON и отчёта.

    Все значения приводим к строке, чтобы json.dump не упал на numpy-типах.
    """
    out = df.reset_index()
    if out.columns[0] == "index":
        out = out.rename(columns={"index": index_name})
    return {
        "columns": out.columns.tolist(),
        "rows": out.astype(str).values.tolist(),
    }


def _add_purpose_names(table: dict) -> dict:
    """Дополняет первую колонку таблицы по целям понятными названиями.

    В таблице `avg_credit_by_purpose` первая колонка содержит A-коды (A40, A41,
    ...). Заменяем их на «название (A-код)», чтобы отчёт читался без расшифровки.
    """
    for row in table["rows"]:
        code = row[0]
        row[0] = f"{PURPOSE_LABELS.get(code, code)} ({code})"
    return table


def build_summary(
    df: pd.DataFrame,
    num_stats: pd.DataFrame,
    outliers: pd.Series,
    rare_levels: dict,
    top_corr: pd.Series,
    groups: dict,
    sql_results: list[dict],
) -> dict:
    """Собирает все ключевые числа в один словарь для report_summary.json."""
    target_counts = df["target_label"].value_counts().to_dict()

    return {
        "shape": list(df.shape),
        "bad_rate": round(float((df["target"] == 1).mean() * 100), 2),
        "target_counts": target_counts,
        "numeric_stats": _df_to_table(num_stats.round(2)),
        "outliers": {k: int(v) for k, v in outliers.items()},
        "rare_levels": rare_levels,
        "top_corr": [
            [decode_feature_name(name), round(float(value), 3)]
            for name, value in top_corr.head(15).items()
        ],
        "bad_rate_checking_status": _df_to_table(
            groups["bad_rate_checking_status"], index_name="checking_status"
        ),
        "bad_rate_credit_history": _df_to_table(
            groups["bad_rate_credit_history"], index_name="credit_history"
        ),
        "bad_rate_purpose": _df_to_table(
            groups["bad_rate_purpose"], index_name="purpose"
        ),
        "avg_credit_by_purpose": _add_purpose_names(
            _df_to_table(groups["avg_credit_by_purpose"], index_name="purpose")
        ),
        "avg_credit_by_target": _df_to_table(
            groups["avg_credit_by_target"], index_name="target"
        ),
        "bad_rate_age_group": _df_to_table(
            groups["bad_rate_age_group"], index_name="age_group"
        ),
        "duration_by_target": _df_to_table(
            groups["duration_by_target"], index_name="target"
        ),
        "sql_queries": sql_results,
    }


def save_artifacts(df: pd.DataFrame, df_enc: pd.DataFrame, summary: dict) -> None:
    """Сохраняет очищенный/закодированный датафреймы и сводку в outputs/."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUT_DIR / "german_clean.pkl", "wb") as f:
        pickle.dump(df, f)
    with open(OUT_DIR / "german_encoded.pkl", "wb") as f:
        pickle.dump(df_enc, f)
    with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"[OK] german_clean.pkl      shape={df.shape}")
    print(f"[OK] german_encoded.pkl    shape={df_enc.shape}")
    print(f"[OK] report_summary.json")

# 11. Главная функция


def main() -> None:
    """Последовательно выполняет все этапы лабораторной работы."""
    banner("Лабораторная работа 3. Анализ набора данных German Credit Data")

    banner("Этап 1. Загрузка и подготовка данных")
    df = load_raw_data()
    validate_data(df)
    cross_check_with_numeric_file(df)
    df = map_target(df)
    handle_missing_values(df)

    print(f"\nИтоговая форма: {df.shape[0]} строк × {df.shape[1]} столбцов")
    print(f"Доля «плохих» заёмщиков: {(df['target'] == 1).mean():.1%}")
    print("\nБаланс целевой переменной:")
    print(df["target_label"].value_counts().to_string())

    banner("Этап 2. Анализ переменных и распределений")
    num_stats, outliers = analyze_numeric(df)
    print("Статистики числовых признаков:")
    print(num_stats.round(2).to_string())
    print("\nЧисло выбросов (правило 1.5×IQR):")
    print(outliers.to_string())

    freq_tables, rare_levels = analyze_categorical(df)
    print("\nТоп-3 категории по каждому категориальному признаку:")
    for col, table in freq_tables.items():
        top3 = table.head(3).index.tolist()
        print(f"  {col}: {top3}")
    print("\nРедкие уровни (доля < 5%):")
    for col, levels in rare_levels.items():
        print(f"  {col}: {levels}")

    banner("Этап 3. Кодирование категориальных признаков")
    df_enc = encode_features(df)
    print("\nТипы данных df_enc:")
    print(df_enc.dtypes.value_counts().to_string())

    banner("Этап 4. Корреляции и агрегации")
    corr_matrix = numeric_correlation_matrix(df)
    top_corr = feature_target_correlations(df_enc)
    print("Топ-10 признаков по корреляции с target (1 = Bad):")
    print(top_corr.head(10).round(3).to_string())

    groups = aggregate_groups(df)
    print("\nДоля Bad по статусу расчётного счёта:")
    print(groups["bad_rate_checking_status"].to_string())
    print("\nСредний кредит по целям:")
    print(groups["avg_credit_by_purpose"].to_string())
    print("\nСредний кредит по статусу:")
    print(groups["avg_credit_by_target"].to_string())

    banner("Этап 5. Визуализация данных")
    _setup_style()
    plot_target_distribution(df)
    plot_histograms_numeric(df)
    plot_boxplots_numeric(df)
    plot_correlation_heatmap(corr_matrix)
    plot_feature_target_correlation(top_corr)
    plot_bad_rate_categoricals(df)
    plot_credit_by_purpose(df)
    plot_age_bad_rate(df)

    banner("Этап 6. Работа с базой данных SQLite")
    sql_results = sqlite_workflow(df)
    for item in sql_results:
        sub(item["title"])
        print(item["sql"])
        print(item["result"])

    banner("Сохранение артефактов")
    summary = build_summary(
        df, num_stats, outliers, rare_levels, top_corr, groups, sql_results
    )
    save_artifacts(df, df_enc, summary)

    banner("Готово")
    print("Графики: outputs/figures/*.png")
    print("База данных: outputs/german_credit.db")
    print("Сводка: outputs/report_summary.json")
    print("\nДля генерации PDF-отчёта выполните:")
    print("    .venv/bin/python src/build_report.py")


if __name__ == "__main__":
    main()
