# חוזה ה־outline

אובייקט אחד עם שלושה שדות בלבד: `{"title": "...", "language": "he", "slides": [...]}`. סדר הרשימה הוא סדר השקופיות.

## שדות בכל שקופית
| שדה | ערך |
|---|---|
| `id` | מזהה ייחודי באנגלית, למשל `l2-example` |
| `title` | כותרת בעברית |
| `level` | `building_blocks`, `orchestration`, `agent`, `harness`, או `general` לשקופית שאינה של רמה |
| `role` | לפי טבלת המבנה ב־SKILL.md |
| `kind` | `title`, `explain`, `code`, `result`, `table`, `diagram`, `sources` |
| `content` | אובייקט לפי ה־`kind`, ראו למטה |
| `notes` | הערות מרצה, 20-60 מילים |
| `source_ids` | רשימה לא ריקה של מזהים מ־`/sources.json` |

## `content` לפי `kind`
| `kind` | שדות חובה |
|---|---|
| `title` | `subtitle` |
| `explain` | `bullets`: רשימת מחרוזות |
| `code` | `code`, `input`, `expected_output`, `output_kind`, `depends_on`, `origin` |
| `result` | `expected_result`, `limitation`, `use_case`, `saved`, `developer_owns` |
| `table` | `columns`: רשימת כותרות; `rows`: רשימת שורות באורך זהה ל־`columns` |
| `diagram` | `boxes`: רשימת `{"label", "detail"}` לפי סדר הזרימה |
| `sources` | `ids`: כל המזהים שמופיעים ב־`source_ids` במצגת. הכותרות והקישורים נלקחים מ־`/sources.json` |

## שדות של שקופית `code`
- `code`: Python תקין. במחרוזת JSON ירידת שורה היא `\n` וגרש כפול הוא `\"`.
- `input`: הקלט שהדוגמה מפעילה, מועתק תו בתו מתוך הקוד.
- `depends_on`: מזהי שקופיות קודמות שהקוד שלהן צריך לרוץ לפני הקוד הזה, או `[]`. ה־imports נמצאים בקוד עצמו או בתלות. המשתנה `CATALOG` (תוכן `/data/catalog.json`) זמין תמיד.
- `output_kind`:
  - `measured`: הקוד רץ ללא מודל. הבדיקה מריצה אותו ומשווה את ההדפסה ל־`expected_output`, ולכן הקוד חייב להדפיס פלט קבוע. מותר לייבא רק `json`, `operator`, `typing`, `typing_extensions`, `pydantic`, `langchain_core` ו־`langgraph`.
  - `illustrative`: הקוד קורא למודל. `expected_output` הוא המחשה, והשקופית תסומן כך.
- `origin`: `source` (קוד מהמקור), `adapted` (התאמה שלנו) או `new` (דוגמה חדשה).

כללים לכל דוגמאות הקוד:
- `get_course` מוגדר עם `@tool` רק ב־`example` של רמה 1. ברמות 2-4 מוסיפים את מזהה השקופית הזו ל־`depends_on` ומשתמשים בכלי בלי להגדיר אותו שוב. מתוך קוד מפעילים אותו ב־`get_course.invoke({"course_id": ...})`.
- שם המודל הוא תמיד `openai:gpt-5.4-mini`.
- פקודה אחת בשורה, ללא `;`. במחרוזות Python השתמשו בגרש בודד, כדי שלא יידרש `\"` ב־JSON.
- תכננו את הקוד ל־14 שורות ו־80 תווים מראש: ללא שורות ריקות, ללא הערות, ורק ה־imports הדרושים.
- ברמה 2 הניתוב אמיתי: פונקציית ניתוב עם שם בוחרת לפי ה־State בין שני יעדים שונים, והארגומנט השלישי של `add_conditional_edges` הוא מיפוי מפורש של שניהם. את ה־reducer מסבירים ב־`mechanism`, ואין חובה להשתמש בו בקוד.
- ברמה 2 ה־State מוגדר עם `TypedDict` מתוך `typing`: `class State(TypedDict):` ומתחתיו שדה בכל שורה, ואז `StateGraph(State)`. לא `StateGraph(dict)`: שם כל צומת דורס את כל ה־State, בניגוד לעדכון החלקי שמוסבר ב־`mechanism`. כדי להישאר ב־14 שורות הסתפקו בשני שדות ובצומת אחד, עם ניתוב שיוצא מ־`START` אל הצומת או אל `END`.
- `thread_id` מופיע רק בדוגמה שיש בה `checkpointer`.
- ברמה 4, `skills=["/skills/"]` עובד רק עם `backend=FilesystemBackend(root_dir="workspace", virtual_mode=True)` מתוך `deepagents.backends`.
- פלט `illustrative` הוא דוגמה לתשובה שהמודל היה כותב, עם נתונים נכונים מהקטלוג, ולא תיאור של מה שקרה.

ברמות 1 ו־2 הדוגמה חייבת להיות מקומית, עם `measured`. ברמות 3 ו־4 הדוגמה קוראת למודל, ולכן `illustrative`.

## דוגמה לשקופית אחת
```json
{
  "id": "l1-example",
  "title": "כלי שקורא קורס מהקטלוג",
  "level": "building_blocks",
  "role": "example",
  "kind": "code",
  "content": {
    "code": "from langchain_core.tools import tool\n\n@tool\ndef get_course(course_id: str) -> dict:\n    \"\"\"Return one course from the local catalog.\"\"\"\n    return next(c for c in CATALOG if c[\"id\"] == course_id)\n\ncourse = get_course.invoke({\"course_id\": \"AG201\"})\nprint(course[\"credits\"], course[\"prerequisites\"])",
    "input": "{\"course_id\": \"AG201\"}",
    "expected_output": "4 ['AG101']",
    "output_kind": "measured",
    "depends_on": [],
    "origin": "new"
  },
  "notes": "כאן אנחנו מפעילים את הכלי ישירות, בלי מודל, ולכן אפשר לבדוק את הפלט בהרצה מקומית. כשנחבר את הכלי למודל, הוא רק יבקש את הפעולה, והקוד שלנו עדיין יהיה זה שמפעיל אותה.",
  "source_ids": ["lab1", "docs-tools"]
}
```

## מה הכלים מחזירים
`validate_outline` ו־`replace_slides` מחזירים `{"status", "checks"}`, באותו מבנה של `checks`. `build_deck` מחזיר:
`{"status", "path", "slide_count", "checks", "rounds_left"}`. כל פריט ב־`checks` הוא `{"check", "ok", "slide_id", "detail"}`.
`output_name` הוא שם קובץ בלבד, ללא תיקייה. הכלי שומר ליד כל גרסה עותק של ה־outline שממנו נבנתה, ולכן ממשיכים לערוך את הטיוטה עצמה.
