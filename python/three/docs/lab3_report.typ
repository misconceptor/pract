#set text(font: "Liberation Serif", size: 14pt)
#set page(paper: "a4", margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm), numbering: "1")
#set par(justify: true, leading: 0.9em, first-line-indent: (amount: 1.25cm, all: true))
#set heading(numbering: "1.1")
#show heading: set text(weight: "bold")
#set figure(supplement: [Рисунок])
#show figure.caption: it => text(size: 12pt)[#it.supplement #it.counter.display(it.numbering) — #it.body]
#set page(numbering: none)

#align(center)[
  Министерство образования Республики Беларусь\
  Белорусский государственный университет\
  Факультет прикладной математики и информатики\
  Кафедра компьютерных технологий и систем
]
#v(1.2cm)
#align(center)[
  #text(size: 16pt, weight: "bold")[ОТЧЁТ]\
  о лабораторной работе № 3\
  по дисциплине «Программирование на Python»
]
#v(0.6cm)
#align(center)[#text(size: 16pt, weight: "bold")[«Анализ набора данных German Credit Data»]]
#v(2cm)
#align(right)[
  Выполнил:\
  студент 3 курса\
  группы 4\
  Гончаренко Артём Игоревич\
  \
  Проверил:\
  Старший преподаватель кафедры КТС\
  Шолтанюк Станислав Витальевич
]
#v(2.5cm)
#align(center)[Минск\
2026]
#pagebreak()
#set page(numbering: "1")
#outline(title: [СОДЕРЖАНИЕ], indent: auto)
#pagebreak()

#heading(numbering: none)[ВВЕДЕНИЕ]
Цель работы — закрепить навыки работы с наборами данных: загрузка и подготовка данных, описательная статистика, визуализация, кодирование категориальных признаков и взаимодействие с базой данных SQLite.

Набор *German Credit Data* содержит информацию о 1000 клиентах банка и их кредитной истории. Каждая запись описывается 20 признаками (7 числовых и 13 категориальных) и целевой переменной, указывающей, является ли клиент добросовестным заёмщиком (`Good`) или проблемным (`Bad`).

В работе применялись открытые библиотеки Python: pandas, numpy, matplotlib, seaborn и sqlite3. Все графики, приведённые ниже, являются примерами визуализации, построенными по исходным данным.

Основные вопросы, которые интересовали при анализе:
+ какие признаки сильнее всего связаны с «плохим» статусом кредита;
+ как различаются суммы и сроки кредитов у «хороших» и «плохих» клиентов;
+ есть ли неожиданные (контринтуитивные) закономерности в данных.

= Загрузка и подготовка данных
== Источник и формат данных
Данные загружены из файла `data/german.txt` — локальной копии набора German Credit Data (UCI). Файл текстовый, значения разделены пробелами, заголовка нет; имена столбцов задаются в коде по спецификации из `data/doc.txt`. Для проверки корректности чтения использован эталонный файл `data/german_data_num.txt`.

После загрузки датафрейм имеет 1000 строк и 22 столбцов (20 признаков + целевая переменная + её метка).

== Обработка пропущенных значений
Пропущенных значений в наборе нет (проверка `isna().sum()` даёт 0). На случай их появления в коде предусмотрено заполнение: медиана для числовых признаков и мода для категориальных.

== Целевая переменная
Исходная кодировка `1 = Good`, `2 = Bad` переведена в бинарный вид `0 = Good`, `1 = Bad`. Доля «плохих» заёмщиков составляет 30.0% — классы несбалансированы (700 Good против 300 Bad), что учитывается при интерпретации.

= Анализ данных

== Описание числовых признаков
Для 7 числовых признаков рассчитаны основные описательные статистики (таблица 1).

#figure(
  table(
    columns: 8,
    align: (left, right, right, right, right, right, right, right),
    [*feature*], [*mean*], [*median*], [*std*], [*min*], [*max*], [*skewness*], [*kurtosis*],
    [duration], [20.9], [18.0], [12.06], [4.0], [72.0], [1.09], [0.92],
    [credit\_amount], [3271.26], [2319.5], [2822.74], [250.0], [18424.0], [1.95], [4.29],
    [installment\_rate], [2.97], [3.0], [1.12], [1.0], [4.0], [-0.53], [-1.21],
    [residence\_since], [2.84], [3.0], [1.1], [1.0], [4.0], [-0.27], [-1.38],
    [age], [35.55], [33.0], [11.38], [19.0], [75.0], [1.02], [0.6],
    [existing\_credits], [1.41], [1.0], [0.58], [1.0], [4.0], [1.27], [1.6],
    [num\_liable], [1.16], [1.0], [0.36], [1.0], [2.0], [1.91], [1.65],
  ),
  caption: [Основные статистики числовых признаков],
  supplement: [Таблица],
)

Ключевые наблюдения:
+ `credit_amount` и `duration` сильно скошены вправо (асимметрия 1.95 и 1.09): среднее больше медианы, поэтому типичную сумму корректнее характеризовать медианой (≈2319 DM).
+ `installment_rate`, `residence_since`, `existing_credits`, `num_liable` — малоразмерные дискретные величины (1–4), их следует рассматривать как порядковые/счётные.
+ Возраст клиентов — от 19 до 75 лет, медиана 33 года.

Выбросы оценены по правилу Тьюки (1.5×IQR); их количество приведено в таблице 2.

#figure(
  table(
    columns: 2,
    align: (left, right),
    [*feature*], [*outliers*],
    [duration], [70],
    [credit\_amount], [72],
    [installment\_rate], [0],
    [residence\_since], [0],
    [age], [23],
    [existing\_credits], [6],
    [num\_liable], [155],
  ),
  caption: [Количество выбросов по правилу 1.5×IQR],
  supplement: [Таблица],
)

Выбросы по `credit_amount` и `duration` — реальные крупные и длинные кредиты, а не ошибки, поэтому они сохранены. Большое число «выбросов» у `num_liable` — артефакт правила IQR для величины с двумя значениями.

== Анализ категориальных признаков
Для 13 категориальных признаков посчитаны частоты и доли уровней. У многих признаков есть доминирующая категория: `credit_history` A32 (53%), `purpose` A43 (28%), `savings_status` A61 (60%), `housing` A152 (71%), `other_debtors` A101 (91%).

Редкие уровни (доля < 5%) зафиксированы у признаков:

+ `credit_history`: A31 (4.9%), A30 (4.0%);
+ `purpose`: A45 (2.2%), A44 (1.2%), A410 (1.2%), A48 (0.9%);
+ `savings_status`: A64 (4.8%);
+ `other_debtors`: A102 (4.1%);
+ `other_installment_plans`: A142 (4.7%);
+ `job`: A171 (2.2%);
+ `foreign_worker`: A202 (3.7%);


= Кодирование категориальных признаков
== Порядковое и бинарное кодирование
Порядковые признаки (`checking_status`, `savings_status`, `employment`, `credit_history`, `job`) закодированы числами по доменной логике «хуже = больше»; бинарные (`telephone`, `foreign_worker`) — в 0/1.

== One-hot кодирование
Номинальные признаки (`purpose`, `personal_status`, `other_debtors`, `property`, `other_installment_plans`, `housing`) разложены в dummy-столбцы. Итоговый датафрейм `df_enc` имеет размер 1000×43 и используется для корреляционного анализа.

= Исследование взаимосвязей

== Корреляция признаков с целевой переменной
Рассчитана корреляция Пирсона каждого закодированного признака с `target` (1 = Bad). Топ-15 признаков по модулю корреляции приведены в таблице 3.

#figure(
  table(
    columns: 2,
    align: (left, right),
    [*feature*], [*corr*],
    [credit\_history], [-0.229],
    [duration], [0.215],
    [checking\_status], [-0.198],
    [credit\_amount], [0.155],
    [housing: собственность (A152)], [-0.135],
    [property: нет имущества (A124)], [0.126],
    [property: недвижимость (A121)], [-0.119],
    [employment], [0.116],
    [other\_installment\_plans: нет (A143)], [-0.113],
    [purpose: радио/ТВ (A43)], [-0.107],
    [purpose: подержанный автомобиль (A41)], [-0.1],
    [purpose: новый автомобиль (A40)], [0.097],
    [other\_installment\_plans: банк (A141)], [0.097],
    [housing: аренда (A151)], [0.093],
    [age], [-0.091],
  ),
  caption: [Корреляция признаков с целевой переменной (топ-15)],
  supplement: [Таблица],
)

Наиболее заметные связи:
+ `duration` (+0.215) — чем дольше срок, тем выше риск;
+ `credit_amount` (+0.155) — крупные кредиты чаще «плохие»;
+ `credit_history` (−0.229) и `checking_status` (−0.198) показывают обратную интуиции зависимость — известная особенность датасета, связанная со смещённой выборкой.

== Группировки и агрегации
Доля «плохих» заёмщиков по статусу счёта приведена в таблице 4.

#figure(
  table(
    columns: 3,
    align: (left, right, right),
    [*checking\_status*], [*n*], [*bad\_rate\_%*],
    [A11], [274], [49.27],
    [A12], [269], [39.03],
    [A13], [63], [22.22],
    [A14], [394], [11.68],
  ),
  caption: [Доля «плохих» заёмщиков по статусу расчётного счёта],
  supplement: [Таблица],
)

Доля «плохих» по кредитной истории — в таблице 5.

#figure(
  table(
    columns: 3,
    align: (left, right, right),
    [*credit\_history*], [*n*], [*bad\_rate\_%*],
    [A30], [40], [62.5],
    [A31], [49], [57.14],
    [A32], [530], [31.89],
    [A33], [88], [31.82],
    [A34], [293], [17.06],
  ),
  caption: [Доля «плохих» заёмщиков по кредитной истории],
  supplement: [Таблица],
)

Средний и медианный кредит по статусу — в таблице 6.

#figure(
  table(
    columns: 4,
    align: (left, right, right, right),
    [*target\_label*], [*n*], [*mean*], [*median*],
    [Bad], [300], [3938.1], [2574.5],
    [Good], [700], [2985.5], [2244.0],
  ),
  caption: [Средний и медианный кредит по статусу],
  supplement: [Таблица],
)

Средний кредит по целям кредитования — в таблице 7.

#figure(
  table(
    columns: 4,
    align: (left, right, right, right),
    [*purpose*], [*n*], [*mean*], [*median*],
    [новый автомобиль (A40)], [234], [3063.0], [1980.0],
    [подержанный автомобиль (A41)], [103], [5370.2], [4788.0],
    [прочее (A410)], [12], [8209.3], [6948.0],
    [мебель/оборудование (A42)], [181], [3067.0], [2578.0],
    [радио/ТВ (A43)], [280], [2487.7], [1890.0],
    [бытовая техника (A44)], [12], [1498.0], [1249.0],
    [ремонт (A45)], [22], [2728.1], [1749.0],
    [образование (A46)], [50], [3180.4], [1884.5],
    [переподготовка (A48)], [9], [1205.9], [932.0],
    [бизнес (A49)], [97], [4158.0], [3161.0],
  ),
  caption: [Средний кредит по целям кредитования],
  supplement: [Таблица],
)

Доля «плохих» по возрастным группам — в таблице 8.

#figure(
  table(
    columns: 3,
    align: (left, right, right),
    [*age\_group*], [*n*], [*bad\_rate\_%*],
    [18-25], [190], [42.11],
    [26-35], [398], [29.65],
    [36-45], [226], [24.34],
    [46-60], [141], [26.24],
    [61+], [45], [22.22],
  ),
  caption: [Доля «плохих» заёмщиков по возрастным группам],
  supplement: [Таблица],
)

У «плохих» клиентов средний кредит выше (3938 против 2985 DM) и средний срок больше (24.9 против 19.2 мес.). Риск максимален в группе 18–25 лет (42%) и снижается с возрастом.

= Визуальный анализ
Ниже приведены примеры визуализаций, построенных по данным. Выбор типа графика определяется смыслом признака: гистограммы — для распределений, boxplot — для разброса и выбросов, тепловая карта — для корреляций, bar-графики — для долей и средних по категориям.

#figure(
  image("../outputs/figures/01_target_distribution.png", width: 55%),
  caption: [Распределение целевой переменной (700 Good / 300 Bad)],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/02_histograms_numeric.png", width: 100%),
  caption: [Гистограммы числовых признаков],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/03_boxplots_numeric.png", width: 100%),
  caption: [Boxplot числовых признаков (выбросы по правилу 1.5×IQR)],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/04_correlation_heatmap.png", width: 80%),
  caption: [Тепловая карта корреляций числовых признаков],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/05_feature_target_correlation.png", width: 75%),
  caption: [Корреляция закодированных признаков с target (1 = Bad)],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/06_bad_rate_categoricals.png", width: 100%),
  caption: [Доля «плохих» заёмщиков по ключевым категориям],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/07_credit_by_purpose.png", width: 80%),
  caption: [Средняя сумма кредита по целям кредитования],
  supplement: [Пример],
)
#figure(
  image("../outputs/figures/08_age_bad_rate.png", width: 60%),
  caption: [Доля «плохих» заёмщиков по возрастным группам],
  supplement: [Пример],
)
= Работа с базой данных SQLite
== Создание базы данных и таблицы
Создана база `outputs/german_credit.db` и таблица `credit_clients` с полями по числу признаков датасета (20 признаков + target + target_label + id).

== Вставка данных
Данные вставлены параметризованным `INSERT` через `executemany` (1000 строк); типы приведены к нативным Python-типам.

== SQL-запросы
Ниже приведены примеры выполненных запросов и их результаты.

*Общая сводка по клиентам*

```sql
SELECT COUNT(*)                        AS total_clients,
                   SUM(CASE WHEN target = 1 THEN 1 ELSE 0 END) AS bad_clients,
                   ROUND(100.0 * AVG(target), 2)   AS bad_rate_pct
            FROM credit_clients;
```

```text
 total_clients  bad_clients  bad_rate_pct
          1000          300         30.00
```

*Средний кредит по статусу (Good/Bad)*

```sql
SELECT target_label,
                   COUNT(*)                      AS n,
                   ROUND(AVG(credit_amount), 2)  AS avg_credit,
                   ROUND(MIN(credit_amount), 2)  AS min_credit,
                   ROUND(MAX(credit_amount), 2)  AS max_credit
            FROM credit_clients
            GROUP BY target_label;
```

```text
target_label   n  avg_credit  min_credit  max_credit
         Bad 300    3,938.13      433.00   18,424.00
        Good 700    2,985.46      250.00   15,857.00
```

*Количество клиентов по целям кредита*

```sql
SELECT purpose, COUNT(*) AS n
            FROM credit_clients
            GROUP BY purpose
            ORDER BY n DESC;
```

```text
purpose   n
    A43 280
    A40 234
    A42 181
    A41 103
    A49  97
    A46  50
    A45  22
    A44  12
   A410  12
    A48   9
```

*Средний кредит по целям кредитования*

```sql
SELECT purpose,
                   ROUND(AVG(credit_amount), 2) AS avg_credit,
                   COUNT(*)                     AS n
            FROM credit_clients
            GROUP BY purpose
            ORDER BY avg_credit DESC;
```

```text
purpose  avg_credit   n
   A410    8,209.33  12
    A41    5,370.22 103
    A49    4,158.04  97
    A46    3,180.40  50
    A42    3,066.99 181
    A40    3,063.03 234
    A45    2,728.09  22
    A43    2,487.65 280
    A44    1,498.00  12
    A48    1,205.89   9
```

*Распределение по возрастным группам*

```sql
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
```

```text
age_group   n  bad_rate_pct
    18-25 190         42.11
    26-35 398         29.65
    36-45 226         24.34
    46-60 141         26.24
      61+  45         22.22
```

*Доля «плохих» по статусу расчётного счёта*

```sql
SELECT checking_status,
                   COUNT(*)                      AS n,
                   ROUND(100.0 * AVG(target), 2) AS bad_rate_pct
            FROM credit_clients
            GROUP BY checking_status
            ORDER BY bad_rate_pct DESC;
```

```text
checking_status   n  bad_rate_pct
            A11 274         49.27
            A12 269         39.03
            A13  63         22.22
            A14 394         11.68
```

*Топ-10 самых крупных кредитов*

```sql
SELECT id, purpose, credit_amount, duration, target_label
            FROM credit_clients
            ORDER BY credit_amount DESC
            LIMIT 10;
```

```text
 id purpose  credit_amount  duration target_label
916    A410          18424        48          Bad
 96     A49          15945        54          Bad
819    A410          15857        36         Good
888     A49          15672        48          Bad
638     A43          15653        60         Good
918     A40          14896         6          Bad
375    A410          14782        60          Bad
237     A40          14555         6          Bad
 64     A49          14421        48          Bad
379     A40          14318        36          Bad
```

*Средний срок кредита по занятости*

```sql
SELECT employment,
                   ROUND(AVG(duration), 2) AS avg_duration,
                   COUNT(*)                AS n
            FROM credit_clients
            GROUP BY employment
            ORDER BY avg_duration DESC;
```

```text
employment  avg_duration   n
       A74         22.99 174
       A75         21.26 253
       A71         20.66  62
       A73         20.37 339
       A72         19.40 172
```

#heading(numbering: none)[ЗАКЛЮЧЕНИЕ]
В работе выполнены все этапы анализа набора German Credit Data: загрузка и проверка данных, описательная статистика, кодирование категориальных признаков, корреляционный и агрегатный анализ, визуализация и работа с базой SQLite.

Наиболее значимые признаки — срок кредита (`duration`), сумма кредита (`credit_amount`), а также категориальные `credit_history` и `checking_status`. «Плохие» клиенты берут более крупные и длинные кредиты; риск выше у молодых (18–25 лет — 42%). Обнаружена контринтуитивная зависимость для `credit_history` и `checking_status`, что объясняется смещённой выборкой датасета и требует осторожной интерпретации.

Дальнейшие направления: построение модели кредитного скоринга, кросс-валидация и метрики с учётом матрицы стоимости, аккуратная работа с редкими категориями.

#heading(numbering: none)[СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ]
+ Hofmann H. Statlog (German Credit Data) Data Set. UCI Machine Learning Repository. URL: https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data
+ Документация pandas. URL: https://pandas.pydata.org/docs/
+ Документация Matplotlib. URL: https://matplotlib.org/stable/
+ Документация Seaborn. URL: https://seaborn.pydata.org/
+ Документация SQLite. URL: https://www.sqlite.org/docs.html
+ Учебные материалы курса. URL: https://edufpmi.bsu.by/course/view.php?id=625
