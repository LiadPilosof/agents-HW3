# מטלה 3: מחולל מצגות עם Deep Agent ו־Skill

Deep Agent קורא Skill, כותב outline מתוך brief ובונה מצגת לימודית בעברית על ארבע רמות ההפשטה. בדיקות דטרמיניסטיות קובעות אם התוצר תקין.

**המצגת הנוכחית:** `workspace/output/run-20261225-151536/deck_v1/deck_v1.pptx`, 22 שקופיות, עברה את כל הבדיקות האוטומטיות.

## מה נותר להשלים

1. **תיקון תוכן ברמה 2 (שקופית 8):** הקוד משתמש ב־`StateGraph(dict)`, ולכן כל צומת דורס את כל ה־State, בניגוד לשקופית 7 שמסבירה עדכון חלקי. יש להוסיף ל־`references/outline_schema.md` שב־Skill דרישה ל־State עם `TypedDict`, להוסיף בדיקה תואמת ב־`outline_checks.py`, ולהריץ שוב את `run_agent.py` (בתשלום, נדרש `OPENAI_API_KEY`).
2. **סקירה חזותית** של כל השקופיות ב־PowerPoint: עברית לצד אנגלית, סוגריים, הזחת קוד וטבלאות. טרם נעשתה.
3. **ייצוא PDF** מהמצגת הסופית, והוספתו לתיקייה.
4. **עדכון** הקובץ הזה ו־`changes.md`, commit, ולבסוף התג `assignment-3`. אין להזיז או למחוק את התג אחרי שנוצר.

אין לתקן שקופיות ידנית: כל תיקון נעשה ב־Skill, בבדיקות או ב־builder, ואחריו בונים מחדש.

## סביבה

| רכיב | גרסה |
|---|---|
| Python | 3.12 (`.python-version`) |
| deepagents / langchain / langgraph | 0.6.8 / 1.3.4 / 1.2.4 |
| langchain-openai / python-pptx | 1.2.2 / 1.0.2 |
| מודל | `gpt-5.4-mini`, ניתן לשינוי ב־`MODEL_NAME` |

הגרסאות זהות לסביבת מעבדות הקורס. `requirements.txt` מכיל תלויות ישירות ו־`requirements.lock` את כל העץ.

**ייצוא PDF:** דורש Microsoft PowerPoint (File → Export → PDF) או LibreOffice. `pymupdf` מרנדר את ה־PDF לתמונות לצורך סקירה. הגופנים הם Arial לעברית ו־Courier New לקוד.

## התקנה

```bash
cd assignment3
uv venv --python 3.12
uv pip install -r requirements.lock
cp .env.example .env   # ואז להוסיף OPENAI_API_KEY; נדרש רק לתהליך הסוכן
```

## הרצה מקומית, ללא מודל וללא מפתח

```bash
.venv/bin/python -m pytest -q
.venv/bin/python smoke_example.py    # workspace/output/smoke/smoke.pptx
.venv/bin/python rebuild.py /outline.json    # בונה ובודק מחדש מה־outline שהוגש
```

## תהליך הסוכן המלא, בתשלום

```bash
.venv/bin/python run_agent.py    # workspace/output/run-<time>/
```

| גבול | ערך |
|---|---|
| קריאות מודל | 40 |
| זמן | 15 דקות |
| בדיקות outline | 6 קריאות `validate_outline` ועוד 6 תיקונים ב־`replace_slides` |
| בניות | 3: בנייה ראשונה ועד שני סבבי תיקון |
| החזרת סוכן שעצר לפני הסוף | 2 |
| קריאות evaluator | 0 |

כל ריצה שומרת `trace.jsonl` (לוג מצומצם, ללא מפתחות), `run_report.json` (סטטוס, בדיקות, סבבים ומה השתנה), את הטיוטות, ולכל גרסה את ה־PPTX, ה־outline והדוח. ריצה שעברה מעדכנת את `workspace/outline.json`. הסוכן רשאי לכתוב רק ל־`/drafts/`.

## קבצים

- `assignment_03.ipynb` - המחברת
- `deck_kit.py` - תבנית לכל סוג שקופית: עברית RTL, קוד LTR
- `smoke_example.py` - דוגמה קטנה של שתי שקופיות
- `workspace/sources.json` - מקורות. `url` מצביע על ה־commit שנקרא בפועל, `assignment_url` על זה שצוין במטלה
- `workspace/data/catalog.json` - נתוני התרחיש המשותף, עוזר קורס
- `workspace/references/level_notes.md` - סיכום המעבדות והתיעוד לפי רמות
- `workspace/skills/four-levels-he-deck/` - ה־Skill: `SKILL.md` וחוזה ה־outline ב־`references/outline_schema.md`
- `workspace/brief.json` - הקלט הראשוני: קהל, מטרות, תרחיש, מספר שקופיות ומקורות מותרים
- `outline_checks.py` - סכימת ה־outline והבדיקות הדטרמיניסטיות, כולל הרצת הדוגמאות המקומיות
- `deck_tools.py` - הכלים של הסוכן: `validate_outline`, `replace_slides` (החלפת שקופיות שלמות בטיוטה) ו־`build_deck`
- `deck_checks.py` - בדיקות על קובץ ה־PPTX אחרי פתיחה מחדש: תוכן, הערות, גבולות, כיוון, גופנים והערכת גלישת טקסט
- `run_agent.py` - הסוכן, הגבולות, הלוג והדוח
- `changes.md` - מה השתנה בין הניסויים ולמה
- `rebuild.py` - בנייה ובדיקה מ־outline קיים, ללא LLM
- `tests/sample_outline.py` - נתוני בדיקה בלבד, לא המצגת המוגשת

הבדיקה מריצה דוגמאות קוד `measured` בתהליך נפרד, ללא מפתחות, עם רשימת imports מותרת ומגבלת זמן. זו הגנה מפני טעויות ולא sandbox.

בדיקת גלישת הטקסט מעריכה רוחב תווים ואינה מחליפה סקירה של המצגת המרונדרת.

## מגבלות ידועות

- המודל אינו דטרמיניסטי: כל ריצה מפיקה outline אחר, והזמן נע בין דקה לשמונה דקות.
- הבדיקות מוודאות מבנה, קוד ופריסה. נכונות הניסוח בעברית דורשת קריאה אנושית.
- דוגמאות `measured` הן קוד שהמודל כתב. רשימת ה־imports ניתנת לעקיפה, וקוד כזה יכול לקרוא קבצים במחשב. לכן יש להריץ רק outline ממקור מוכר.
