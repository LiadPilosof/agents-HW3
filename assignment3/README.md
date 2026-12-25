# מטלה 3: מחולל מצגות עם Deep Agent ו־Skill

**מצב נוכחי: שלב ד׳ (הכלי `build_deck`).** תהליך הסוכן עדיין לא מומש, ולכן עדיין אין `outline.json`.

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
cp .env.example .env   # ואז להוסיף OPENAI_API_KEY; לא נדרש לשלב א׳
```

## הרצה מקומית, ללא מודל וללא מפתח

```bash
.venv/bin/python -m pytest -q
.venv/bin/python smoke_example.py    # workspace/output/smoke/smoke.pptx
.venv/bin/python rebuild.py /outline.json    # workspace/output/local-<time>/ (אחרי שקיים outline.json)
```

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
- `deck_tools.py` - הכלים של הסוכן: `validate_outline` ו־`build_deck`
- `deck_checks.py` - בדיקות על קובץ ה־PPTX אחרי פתיחה מחדש: תוכן, הערות, גבולות, כיוון, גופנים והערכת גלישת טקסט
- `rebuild.py` - בנייה ובדיקה מ־outline קיים, ללא LLM
- `tests/sample_outline.py` - נתוני בדיקה בלבד, לא המצגת המוגשת

הבדיקה מריצה דוגמאות קוד `measured` בתהליך נפרד, ללא מפתחות, עם רשימת imports מותרת ומגבלת זמן. זו הגנה מפני טעויות ולא sandbox.

בדיקת גלישת הטקסט מעריכה רוחב תווים ואינה מחליפה סקירה של המצגת המרונדרת.
