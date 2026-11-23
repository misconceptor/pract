# -*- coding: utf-8 -*-
"""
Генератор Typst-отчёта по лабораторной работе 3 (оформление по стандарту курсовых).

Скрипт читает сводку `outputs/report_summary.json` (её создаёт `src/main.py`)
и графики из `outputs/figures/`, затем генерирует `docs/lab3_report.typ`
и компилирует его в `docs/lab3_report.pdf` через Typst.

Запуск (из корня проекта pylab/):

    .venv/bin/python src/build_report.py

Оформление: Liberation Serif (метрический аналог Times New Roman), 14 пт,
1.5 интервала, поля 30/15/20/20 мм, абзацный отступ 1.25 см, титульный лист,
содержание, нумерованные разделы, список источников.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
FIG_DIR = OUT_DIR / "figures"
SUMMARY_PATH = OUT_DIR / "report_summary.json"
TYP_PATH = ROOT / "docs" / "lab3_report.typ"
PDF_PATH = ROOT / "docs" / "lab3_report.pdf"

FIG_PREFIX = "../outputs/figures"


def esc(value) -> str:
    """Экранирует текст для безопасной вставки внутрь Typst-скобок [... ]."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("_", "\\_")
    )


def cell(value) -> str:
    """Обычная ячейка таблицы."""
    return f"[{esc(value)}]"


def header_cell(value) -> str:
    """Ячейка-заголовок (жирный текст)."""
    return f"[*{esc(value)}*]"

def _typst_table_src(tbl: dict, columns: list[str] | None = None) -> str:
    """Возвращает исходник Typst-таблицы (без ведущей решётки)."""
    all_columns: list[str] = tbl["columns"]
    cols = list(columns) if columns else list(all_columns)
    idx = {name: i for i, name in enumerate(all_columns)}
    rows: list[list] = tbl["rows"]

    align = "(" + ", ".join(["left"] + ["right"] * (len(cols) - 1)) + ")"
    lines = [f"  columns: {len(cols)},", f"  align: {align},"]
    lines.append("  " + ", ".join(header_cell(c) for c in cols) + ",")
    for row in rows:
        values = [row[idx[c]] for c in cols]
        lines.append("  " + ", ".join(cell(v) for v in values) + ",")
    return "table(\n" + "\n".join(lines) + "\n)"


def typst_table(
    tbl: dict,
    columns: list[str] | None = None,
    caption: str | None = None,
) -> str:
    """Строит Typst-таблицу; при наличии caption оборачивает её в figure.

    Благодаря `supplement: [Таблица]` подпись автоматически нумеруется
    как «Таблица N» (нумерация сквозная по документу).
    """
    src = _typst_table_src(tbl, columns)
    if caption:
        indented = "\n".join("  " + line for line in src.splitlines())
        return (
            "#figure(\n"
            + indented
            + ",\n"
            + f"  caption: [{esc(caption)}],\n"
            + "  supplement: [Таблица],\n"
            + ")"
        )
    return "#" + src


def raw_block(text: str, lang: str = "text") -> str:
    """Моноширинный блок (для SQL и результатов запросов)."""
    return f"```{lang}\n{text}\n```"


def image_block(filename: str, width: int, caption: str) -> str:
    """Рисунок с автоматической подписью «Пример N»."""
    return (
        "#figure(\n"
        f'  image("{FIG_PREFIX}/{filename}", width: {width}%),\n'
        f"  caption: [{esc(caption)}],\n"
        "  supplement: [Пример],\n"
        ")"
    )

def build_typst(s: dict) -> str:
    """Собирает полный текст Typst-отчёта из сводки `s`."""
    parts: list[str] = []

    # Оформление по стандарту курсовых: Liberation Serif (аналог Times New Roman),
    # 14 пт, 1.5 интервала, поля 30/15/20/20 мм, абзацный отступ 1.25 см.
    parts.append(
        '#set text(font: "Liberation Serif", size: 14pt)\n'
        '#set page(paper: "a4", margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm), numbering: "1")\n'
        '#set par(justify: true, leading: 0.9em, first-line-indent: (amount: 1.25cm, all: true))\n'
        '#set heading(numbering: "1.1")\n'
        '#show heading: set text(weight: "bold")\n'
        '#set figure(supplement: [Рисунок])\n'
        '#show figure.caption: it => text(size: 12pt)[#it.supplement #it.counter.display(it.numbering) — #it.body]\n'
        '#set page(numbering: none)\n'
    )

    # Титульный лист (значения в квадратных скобках заменить на свои).
    parts.append(
        '#align(center)[\n'
        '  Министерство образования Республики Беларусь\\\n'
        '  Белорусский государственный университет\\\n'
        '  Факультет прикладной математики и информатики\\\n'
        '  Кафедра компьютерных технологий и систем\n'
        ']\n'
        '#v(1.2cm)\n'
        '#align(center)[\n'
        '  #text(size: 16pt, weight: "bold")[ОТЧЁТ]\\\n'
        '  о лабораторной работе № 3\\\n'
        '  по дисциплине «Программирование на Python»\n'
        ']\n'
        '#v(0.6cm)\n'
        '#align(center)[#text(size: 16pt, weight: "bold")[«Анализ набора данных German Credit Data»]]\n'
        '#v(2cm)\n'
        '#align(right)[\n'
        '  Выполнил:\\\n'
        '  студент 3 курса\\\n'
        '  группы 4\\\n'
        '  Гончаренко Артём Игоревич\\\n'
        '  \\\n'
        '  Проверил:\\\n'
        '  Старший преподаватель кафедры КТС\\\n'
        '  Шолтанюк Станислав Витальевич\n'
        ']\n'
        '#v(2.5cm)\n'
        '#align(center)[Минск\\\n2026]\n'
        '#pagebreak()\n'
        '#set page(numbering: "1")\n'
        '#outline(title: [СОДЕРЖАНИЕ], indent: auto)\n'
        '#pagebreak()\n'
    )

    # Введение (без номера).
    parts.append(
        "#heading(numbering: none)[ВВЕДЕНИЕ]\n"
        "Цель работы — закрепить навыки работы с наборами данных: загрузка и "
        "подготовка данных, описательная статистика, визуализация, кодирование "
        "категориальных признаков и взаимодействие с базой данных SQLite.\n\n"
        "Набор *German Credit Data* содержит информацию о 1000 клиентах банка и их "
        "кредитной истории. Каждая запись описывается 20 признаками (7 числовых и "
        "13 категориальных) и целевой переменной, указывающей, является ли клиент "
        "добросовестным заёмщиком (`Good`) или проблемным (`Bad`).\n\n"
        "В работе применялись открытые библиотеки Python: pandas, numpy, matplotlib, "
        "seaborn и sqlite3. Все графики, приведённые ниже, являются примерами "
        "визуализации, построенными по исходным данным.\n\n"
        "Основные вопросы, которые интересовали при анализе:\n"
        "+ какие признаки сильнее всего связаны с «плохим» статусом кредита;\n"
        "+ как различаются суммы и сроки кредитов у «хороших» и «плохих» клиентов;\n"
        "+ есть ли неожиданные (контринтуитивные) закономерности в данных.\n"
    )

    # 1. Загрузка и подготовка данных.
    parts.append(
        "= Загрузка и подготовка данных\n"
        "== Источник и формат данных\n"
        "Данные загружены из файла `data/german.txt` — локальной копии набора "
        "German Credit Data (UCI). Файл текстовый, значения разделены пробелами, "
        "заголовка нет; имена столбцов задаются в коде по спецификации из "
        "`data/doc.txt`. Для проверки корректности чтения использован эталонный "
        "файл `data/german_data_num.txt`.\n\n"
        f"После загрузки датафрейм имеет {s['shape'][0]} строк и {s['shape'][1]} "
        "столбцов (20 признаков + целевая переменная + её метка).\n\n"
        "== Обработка пропущенных значений\n"
        "Пропущенных значений в наборе нет (проверка `isna().sum()` даёт 0). На "
        "случай их появления в коде предусмотрено заполнение: медиана для числовых "
        "признаков и мода для категориальных.\n\n"
        "== Целевая переменная\n"
        "Исходная кодировка `1 = Good`, `2 = Bad` переведена в бинарный вид "
        "`0 = Good`, `1 = Bad`. Доля «плохих» заёмщиков составляет "
        f"{s['bad_rate']:.1f}% — классы несбалансированы "
        f"({s['target_counts']['Good']} Good против {s['target_counts']['Bad']} Bad), "
        "что учитывается при интерпретации.\n"
    )

    # 2. Анализ данных.
    num_cols = ["feature", "mean", "median", "std", "min", "max", "skewness", "kurtosis"]
    parts.append("= Анализ данных\n")
    parts.append(
        "== Описание числовых признаков\n"
        "Для 7 числовых признаков рассчитаны основные описательные статистики "
        "(таблица 1).\n\n"
        + typst_table(
            s["numeric_stats"],
            columns=num_cols,
            caption="Основные статистики числовых признаков",
        )
        + "\n\n"
        "Ключевые наблюдения:\n"
        "+ `credit_amount` и `duration` сильно скошены вправо (асимметрия 1.95 и "
        "1.09): среднее больше медианы, поэтому типичную сумму корректнее "
        "характеризовать медианой (≈2319 DM).\n"
        "+ `installment_rate`, `residence_since`, `existing_credits`, `num_liable` — "
        "малоразмерные дискретные величины (1–4), их следует рассматривать как "
        "порядковые/счётные.\n"
        "+ Возраст клиентов — от 19 до 75 лет, медиана 33 года.\n\n"
        "Выбросы оценены по правилу Тьюки (1.5×IQR); их количество приведено в "
        "таблице 2.\n\n"
        + typst_table(
            {
                "columns": ["feature", "outliers"],
                "rows": [[k, str(v)] for k, v in s["outliers"].items()],
            },
            columns=["feature", "outliers"],
            caption="Количество выбросов по правилу 1.5×IQR",
        )
        + "\n\n"
        "Выбросы по `credit_amount` и `duration` — реальные крупные и длинные "
        "кредиты, а не ошибки, поэтому они сохранены. Большое число «выбросов» у "
        "`num_liable` — артефакт правила IQR для величины с двумя значениями.\n"
    )

    rare = s["rare_levels"]
    parts.append(
        "== Анализ категориальных признаков\n"
        "Для 13 категориальных признаков посчитаны частоты и доли уровней. У многих "
        "признаков есть доминирующая категория: `credit_history` A32 (53%), "
        "`purpose` A43 (28%), `savings_status` A61 (60%), `housing` A152 (71%), "
        "`other_debtors` A101 (91%).\n\n"
        "Редкие уровни (доля < 5%) зафиксированы у признаков:\n"
    )
    rare_lines = []
    for col, levels in rare.items():
        text = ", ".join(f"{k} ({v}%)" for k, v in levels.items())
        rare_lines.append(f"+ `{col}`: {text};\n")
    if rare_lines:
        parts.append("".join(rare_lines) + "\n")
    else:
        parts.append("(редких уровней нет)\n\n")

    # 3. Кодирование признаков.
    parts.append(
        "= Кодирование категориальных признаков\n"
        "== Порядковое и бинарное кодирование\n"
        "Порядковые признаки (`checking_status`, `savings_status`, `employment`, "
        "`credit_history`, `job`) закодированы числами по доменной логике «хуже = "
        "больше»; бинарные (`telephone`, `foreign_worker`) — в 0/1.\n\n"
        "== One-hot кодирование\n"
        "Номинальные признаки (`purpose`, `personal_status`, `other_debtors`, "
        "`property`, `other_installment_plans`, `housing`) разложены в dummy-"
        "столбцы. Итоговый датафрейм `df_enc` имеет размер 1000×43 и используется "
        "для корреляционного анализа.\n"
    )

    # 4. Исследование взаимосвязей.
    parts.append("= Исследование взаимосвязей\n")
    parts.append(
        "== Корреляция признаков с целевой переменной\n"
        "Рассчитана корреляция Пирсона каждого закодированного признака с `target` "
        "(1 = Bad). Топ-15 признаков по модулю корреляции приведены в таблице 3.\n\n"
        + typst_table(
            {
                "columns": ["feature", "corr"],
                "rows": [[n, str(v)] for n, v in s["top_corr"]],
            },
            columns=["feature", "corr"],
            caption="Корреляция признаков с целевой переменной (топ-15)",
        )
        + "\n\n"
        "Наиболее заметные связи:\n"
        "+ `duration` (+0.215) — чем дольше срок, тем выше риск;\n"
        "+ `credit_amount` (+0.155) — крупные кредиты чаще «плохие»;\n"
        "+ `credit_history` (−0.229) и `checking_status` (−0.198) показывают "
        "обратную интуиции зависимость — известная особенность датасета, связанная "
        "со смещённой выборкой.\n"
    )

    parts.append(
        "== Группировки и агрегации\n"
        "Доля «плохих» заёмщиков по статусу счёта приведена в таблице 4.\n\n"
        + typst_table(
            s["bad_rate_checking_status"],
            caption="Доля «плохих» заёмщиков по статусу расчётного счёта",
        )
        + "\n\n"
        "Доля «плохих» по кредитной истории — в таблице 5.\n\n"
        + typst_table(
            s["bad_rate_credit_history"],
            caption="Доля «плохих» заёмщиков по кредитной истории",
        )
        + "\n\n"
        "Средний и медианный кредит по статусу — в таблице 6.\n\n"
        + typst_table(
            s["avg_credit_by_target"],
            caption="Средний и медианный кредит по статусу",
        )
        + "\n\n"
        "Средний кредит по целям кредитования — в таблице 7.\n\n"
        + typst_table(
            s["avg_credit_by_purpose"],
            caption="Средний кредит по целям кредитования",
        )
        + "\n\n"
        "Доля «плохих» по возрастным группам — в таблице 8.\n\n"
        + typst_table(
            s["bad_rate_age_group"],
            caption="Доля «плохих» заёмщиков по возрастным группам",
        )
        + "\n\n"
        "У «плохих» клиентов средний кредит выше (3938 против 2985 DM) и средний "
        "срок больше (24.9 против 19.2 мес.). Риск максимален в группе 18–25 лет "
        "(42%) и снижается с возрастом.\n"
    )

    # 5. Визуальный анализ (графики-примеры).
    parts.append(
        "= Визуальный анализ\n"
        "Ниже приведены примеры визуализаций, построенных по данным. Выбор типа "
        "графика определяется смыслом признака: гистограммы — для распределений, "
        "boxplot — для разброса и выбросов, тепловая карта — для корреляций, "
        "bar-графики — для долей и средних по категориям.\n"
    )
    parts.append(image_block(
        "01_target_distribution.png", 55,
        "Распределение целевой переменной (700 Good / 300 Bad)",
    ))
    parts.append(image_block(
        "02_histograms_numeric.png", 100,
        "Гистограммы числовых признаков",
    ))
    parts.append(image_block(
        "03_boxplots_numeric.png", 100,
        "Boxplot числовых признаков (выбросы по правилу 1.5×IQR)",
    ))
    parts.append(image_block(
        "04_correlation_heatmap.png", 80,
        "Тепловая карта корреляций числовых признаков",
    ))
    parts.append(image_block(
        "05_feature_target_correlation.png", 75,
        "Корреляция закодированных признаков с target (1 = Bad)",
    ))
    parts.append(image_block(
        "06_bad_rate_categoricals.png", 100,
        "Доля «плохих» заёмщиков по ключевым категориям",
    ))
    parts.append(image_block(
        "07_credit_by_purpose.png", 80,
        "Средняя сумма кредита по целям кредитования",
    ))
    parts.append(image_block(
        "08_age_bad_rate.png", 60,
        "Доля «плохих» заёмщиков по возрастным группам",
    ))

    # 6. Работа с базой данных SQLite.
    parts.append(
        "= Работа с базой данных SQLite\n"
        "== Создание базы данных и таблицы\n"
        "Создана база `outputs/german_credit.db` и таблица `credit_clients` с полями "
        "по числу признаков датасета (20 признаков + target + target_label + id).\n\n"
        "== Вставка данных\n"
        "Данные вставлены параметризованным `INSERT` через `executemany` (1000 "
        "строк); типы приведены к нативным Python-типам.\n\n"
        "== SQL-запросы\n"
        "Ниже приведены примеры выполненных запросов и их результаты.\n"
    )
    for query in s["sql_queries"]:
        parts.append(f"*{esc(query['title'])}*\n")
        parts.append(raw_block(query["sql"], "sql") + "\n")
        parts.append(raw_block(query["result"], "text") + "\n")

    # Заключение (без номера).
    parts.append(
        "#heading(numbering: none)[ЗАКЛЮЧЕНИЕ]\n"
        "В работе выполнены все этапы анализа набора German Credit Data: загрузка и "
        "проверка данных, описательная статистика, кодирование категориальных "
        "признаков, корреляционный и агрегатный анализ, визуализация и работа с "
        "базой SQLite.\n\n"
        "Наиболее значимые признаки — срок кредита (`duration`), сумма кредита "
        "(`credit_amount`), а также категориальные `credit_history` и "
        "`checking_status`. «Плохие» клиенты берут более крупные и длинные кредиты; "
        "риск выше у молодых (18–25 лет — 42%). Обнаружена контринтуитивная "
        "зависимость для `credit_history` и `checking_status`, что объясняется "
        "смещённой выборкой датасета и требует осторожной интерпретации.\n\n"
        "Дальнейшие направления: построение модели кредитного скоринга, "
        "кросс-валидация и метрики с учётом матрицы стоимости, аккуратная работа с "
        "редкими категориями.\n"
    )

    # Список использованных источников (без номера).
    parts.append(
        "#heading(numbering: none)[СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ]\n"
        "+ Hofmann H. Statlog (German Credit Data) Data Set. UCI Machine Learning "
        "Repository. URL: https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data\n"
        "+ Документация pandas. URL: https://pandas.pydata.org/docs/\n"
        "+ Документация Matplotlib. URL: https://matplotlib.org/stable/\n"
        "+ Документация Seaborn. URL: https://seaborn.pydata.org/\n"
        "+ Документация SQLite. URL: https://www.sqlite.org/docs.html\n"
        "+ Учебные материалы курса. URL: https://edufpmi.bsu.by/course/view.php?id=625\n"
    )

    return "\n".join(parts)


def main() -> None:
    """Читает сводку, генерирует .typ и компилирует PDF."""
    if not SUMMARY_PATH.exists():
        raise SystemExit(
            "Не найден report_summary.json. Сначала запустите:\n"
            "    .venv/bin/python src/main.py"
        )

    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    typ_text = build_typst(summary)

    TYP_PATH.parent.mkdir(parents=True, exist_ok=True)
    TYP_PATH.write_text(typ_text, encoding="utf-8")
    print(f"[OK] Typst-исходник сохранён: {TYP_PATH.relative_to(ROOT)}")

    result = subprocess.run(
        ["typst", "compile", "--root", str(ROOT), str(TYP_PATH), str(PDF_PATH)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stderr)
        raise SystemExit("Ошибка компиляции Typst-отчёта")

    print(f"[OK] PDF-отчёт сохранён: {PDF_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()





