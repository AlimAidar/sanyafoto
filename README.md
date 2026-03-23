# sanyafoto

Пакет с 50 вертикальными 9:16 вариантами реалистичных phone-photo сцен, где буклет Dodo Pizza остается единым референсом и не меняется по дизайну между генерациями.

## Что лежит в репозитории

- `assets/booklet/booklet_reference.png` — неизменяемый PNG-референс буклета.
- `assets/generated/variant_01.jpg` ... `variant_50.jpg` — итоговые JPEG-варианты.
- `assets/generated/contact_sheet.jpg` — контакт-лист для быстрого просмотра всей серии.
- `assets/backgrounds/*.jpg` — открытые фоны дверей/калиток/стен, на которых построены сцены.
- `assets/backgrounds/sources.csv` — ссылки на использованные исходники фонов.
- `prompts/doorhanger_variants.csv` — manifest с параметрами каждого кадра и готовым RU-промптом.
- `scripts/generate_variants.py` — генератор всей серии.

## Как пересобрать серию

```bash
python3 -m pip install -r requirements.txt
python3 scripts/generate_variants.py --count 50
```

## Что делает генератор

- сохраняет буклет как единый референс без перестройки дизайна;
- собирает 50 неповторяющихся 9:16 кадров;
- меняет фон, кроп, точку подвеса, тип опоры, свет и общий phone-photo grade;
- сохраняет manifest, чтобы серию можно было повторить или доработать.
