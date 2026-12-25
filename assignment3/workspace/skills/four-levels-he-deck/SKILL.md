---
name: four-levels-he-deck
description: Create a technical Hebrew presentation explaining the four LangChain abstraction levels, with code, sources and validation. Use when a brief asks for a full Hebrew lesson deck about ChatOpenAI and tools, StateGraph, create_agent and create_deep_agent, or when a build_deck report for such a deck lists failures to fix.
---

# מצגת ארבע רמות

## מתי להשתמש
כאשר נדרשת מצגת לימודית מלאה בעברית (20-24 שקופיות) על ארבע רמות ההפשטה, או כאשר דוח של `build_deck` דורש תיקון.
לא מתאים לשקופית בודדת או למצגת בנושא אחר.

## תהליך
1. קראו את `/brief.json`, `/sources.json`, `/references/level_notes.md` ו־`/data/catalog.json`.
2. קראו את `/skills/four-levels-he-deck/references/outline_schema.md` לפני שכותבים שקופית כלשהי. שם מוגדר מה נכנס ל־`content` בכל `kind`.
3. תכננו את כל השקופיות לפי הטבלה שלמטה, ואז כתבו את כל ה־outline ל־`/drafts/outline_1.json` בקריאת `write_file` אחת.
4. הפעילו `validate_outline(spec_path="/drafts/outline_1.json")`. תקנו כל בדיקה עם `ok: false` ובדקו שוב, עד 6 בדיקות. בדיקה זו אינה נספרת כסבב תיקון.
   - ליקוי בשקופיות בודדות: `replace_slides(spec_path, slides)` בקריאה אחת, עם כל השקופיות המתוקנות במלואן. הכלי מחליף לפי `id` ומחזיר מיד בדיקה חדשה, ולכן אין צורך להפעיל אחריו `validate_outline`. עד 6 קריאות. אין צורך לקרוא שוב את הטיוטה.
   - ליקוי ברוב השקופיות: כתבו outline שלם לקובץ הבא, `/drafts/outline_2.json`. `write_file` אינו דורס קובץ קיים.
5. הפעילו `build_deck` עם הטיוטה האחרונה ועם `output_name="deck_v1.pptx"`. הכלי בונה את כל המצגת בקריאה אחת.
6. קראו את הדוח שחזר ופעלו לפי "תיקון כשל".

## מבנה כל שקופית
אלה כל השדות, וכולם חובה. התוכן עצמו נמצא רק בתוך `content`:
```json
{"id": "l1-mechanism", "title": "...", "level": "building_blocks", "role": "mechanism", "kind": "explain",
 "content": {"bullets": ["...", "...", "..."]}, "notes": "...", "source_ids": ["lab1"]}
```

## מבנה המצגת
ברירת המחדל היא 22 שקופיות. אם ב־brief מספר אחר, הוסיפו או הסירו רק שקופיות שאינן חובה.

| מיקום | `role` | `kind` | חובה |
|---|---|---|---|
| 1 | `title` | `title` | כן |
| 2 | `goals` | `explain` | כן |
| 3 | `architecture` | `diagram` | כן |
| 4-15 | לכל רמה, לפי הסדר: `mechanism`, `example`, `result` | `explain`, `code`, `result` | כן |
| 16 | `comparison` | `table` | כן |
| 17 | `choice` | `explain` | לא |
| 18 | `skill` | `explain` | לא |
| 19 | `process` | `diagram` | כן |
| 20 | `checks` | `explain` | לא |
| 21 | `summary` | `explain` | לא |
| 22 | `sources` | `sources` | כן |

שלוש השקופיות של כל רמה:
- **`mechanism`**: מה הרכיב עושה, אילו פונקציות API משתתפות ומה הן מחזירות.
- מונחים שחייבים להיות מוסברים בשקופיות הרמה: רמה 1 `ChatOpenAI`, `AIMessage`, `ToolMessage`, `@tool`; רמה 2 `StateGraph`, `add_conditional_edges`, `reducer`; רמה 3 `create_agent`, `checkpointer`, `Middleware`; רמה 4 `write_todos`, `task`, `Skill`, `FilesystemBackend`.
- **`example`**: קוד קצר עם קלט ופלט, על התרחיש המשותף.
- **`result`**: `expected_result` מסביר את הפלט המסוים של שקופית ה־`example`. `saved` הוא מה שהמפתח כבר לא כותב, לפי שורת "נחסך" של הרמה ב־`level_notes.md`. לולאת הכלים נחסכת רק מרמה 3. אותו תוכן מופיע גם בעמודת החיסכון ב־`comparison`. `developer_owns` הוא מה שעדיין עליו לכתוב או לבדוק.

## תוכן
- תרחיש אחד לכל המצגת: עוזר קורס שקורא את `/data/catalog.json`. בכל הרמות אותם מזהי קורסים, אותם שדות ואותו כלי `get_course`, שמוגדר פעם אחת ב־`example` של רמה 1. ברמה 4 התרחיש מתרחב ליצירת מדריך לימוד.
- כל שקופית `mechanism` מרמה 2 והלאה נפתחת במה שהשתנה לעומת הרמה הקודמת.
- כתבו עברית טבעית ומלאה, כמו מרצה שמסביר בכיתה. State הוא "מצב". זיכרון קיים רק כשהמפתח מוסיף checkpointer ו־`thread_id`.
- ככל שעולים ברמה הנוחות גדלה והשליטה הישירה קטנה. הציגו זאת כפשרה, גם בסיכום, וציינו מתי רמה נמוכה יותר מתאימה.
- בשקופיות `skill`, `process` ו־`checks` תארו את התהליך שבקובץ הזה: קריאת ה־Skill, outline, בדיקה, בנייה, בדיקת הקובץ ועד שני סבבי תיקון, ואז עצירה תמיד. מספרים ותוצאות של ריצה מופיעים רק אם הם כתובים ב־brief.

## מקורות והערות מרצה
- כל טענה טכנית נשענת על `level_notes.md`, וה־`source_ids` של השקופית הם המזהים שמופיעים שם ליד הטענה. מותרים רק מזהים שקיימים ב־`/sources.json` ומאושרים ב־brief.
- בכל שקופית 20-60 מילים של הערות מרצה בעברית: למה הקוד בנוי כך, מה המגבלה, או מה הקשר לשקופית הקודמת. ההערה מוסיפה על הכתוב בשקופית.

## כללי תצוגה
- עברית מימין לשמאל; Python משמאל לימין. הכיוון, היישור, הצבעים והפונטים (Arial לעברית, Courier New לקוד) נקבעים ב־builder לפי ה־`kind`, ולכן ב־outline כותבים טקסט נקי, ללא Markdown וללא תווי כיווניות.
- גודל הפונט קבוע לכל תבנית: כותרת 30, הסבר 24, תוצאה 20, טבלה וקוד 16. כשטקסט חורג, מקצרים אותו.
- פותחים כל שורה בעברית במילה עברית, ושם API באנגלית מופיע בהמשכה: "הפונקציה create_agent מחזירה גרף מהודר".
- כותבים ראשי תיבות עם ״ (U+05F4), כדי לא לשבור את ה־JSON.

| רכיב | מגבלה |
|---|---|
| כותרת | 45 תווים |
| `bullets` | 3-5 שורות, עד 14 מילים בשורה |
| `code` | 14 שורות, 80 תווים בשורה, הזחה של 4 רווחים |
| `input` | שורה אחת, 80 תווים |
| `expected_output` | 2 שורות, 80 תווים בשורה |
| שדה ב־`result` | 14 מילים |
| `table` | עד 5 עמודות ו־5 שורות, 6 מילים בתא |
| `diagram` | 3-6 תיבות, תווית עד 4 מילים, `detail` עד 8 מילים |

## בדיקה עצמית לפני `validate_outline`
- [ ] מספר השקופיות תואם ל־brief, וכל `id` ייחודי.
- [ ] כל שקופיות החובה קיימות, ולכל רמה יש `mechanism`, `example` ו־`result`.
- [ ] לכל שקופית יש הערות ו־`source_ids`, וכל המגבלות בטבלה נשמרות.
- [ ] כל שדה מכיל תוכן סופי, ללא טקסט זמני.
- [ ] דוגמת הקוד של כל רמה משתמשת ב־API של הרמה וב־`get_course`, ישירות או דרך `depends_on`.

## תיקון כשל
- **`status` הוא `passed`**: עצרו ודווחו על הנתיב ועל מספר השקופיות שהכלי החזיר.
- **`status` הוא `failed`**: תקנו ב־`replace_slides` את השקופיות שמופיעות ב־`checks` עם `ok: false`, ובנו שוב בשם הגרסה הבא: `deck_v2.pptx`, ואז `deck_v3.pptx`. `path` ריק פירושו שה־outline נפסל ולא נבנה קובץ.
- **`status` הוא `error`** (נתיב או JSON לא תקינים): תקנו את הארגומנט או את הקובץ לפי `detail`. גם ניסיון זה נספר כסבב.
- **`rounds_left` הוא 0**: עצרו. דווחו שהמצגת לא עברה ופרטו את הליקויים שנותרו. לכל היותר שני סבבי תיקון אחרי הבנייה הראשונה.

הדיווח הסופי מצטט את הדוח של הכלי. שיפוט שלכם על איכות המצגת אינו מחליף אותו.
