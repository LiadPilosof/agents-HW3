# הערות מקור לארבע הרמות

סיכום שלנו למעבדות ולתיעוד. המזהים בסוגריים מרובעים מפנים אל `sources.json`.
שמות ה־API נבדקו מול הגרסאות שב־`requirements.txt`.

## 1. אבני בניין: `ChatOpenAI`, הודעות, `@tool`
- `llm.invoke(messages)` מחזיר `AIMessage`. התשובה נמצאת ב־`.content`, ובקשות לכלים ב־`.tool_calls`. [lab1]
- `@tool` הופך פונקציה לכלי: ה־docstring הוא התיאור שהמודל קורא, ו־type hints הם סכימת הארגומנטים. [lab1, docs-tools]
- `llm.bind_tools([...])` רק מציג את הכלים למודל. המודל מבקש פעולה; הקוד שלנו מפעיל אותה ומחזיר `ToolMessage` עם אותו `tool_call_id`. [lab1]
- באחריות המפתח: הלולאה כולה, עצירה, שגיאות וזיכרון.

## 2. תזמור: `StateGraph`
- חמישה צעדים: מגדירים State, יוצרים builder, מוסיפים צמתים, מוסיפים קשתות, `compile()`. [lab2]
- צומת הוא פונקציה שמקבלת את ה־State ומחזירה עדכון חלקי. ברירת המחדל היא דריסת השדה; reducer כמו `add_messages` צובר. [lab2, docs-graph-api]
- `add_conditional_edges` מנתב לפי ה־State. `ToolNode` מריץ כלים ו־`tools_condition` בוחר בין כלים לסיום. [lab2]
- גרף אינו מחייב LLM, ולכן אפשר להריץ דוגמה מקומית מלאה. [lab2]
- זיכרון בין הפעלות דורש checkpointer ו־`thread_id`. [lab2]
- באחריות המפתח: תכנון הזרימה, ה־State ותנאי העצירה.

## 3. סוכן: `create_agent`
- מקבל מודל, כלים ו־`system_prompt` ומחזיר גרף LangGraph מהודר עם לולאת מודל־כלים מוכנה. [lab3, docs-agents]
- `checkpointer` עם `thread_id` מוסיף זיכרון; `response_format` מחזיר אובייקט ב־`structured_response`. [lab3]
- Middleware מתערב לפני קריאת מודל, אחריה או סביב כלי. דוגמה: `@wrap_tool_call` לרישום קריאות. [lab3]
- באחריות המפתח: איכות הכלים, הרשאות, מגבלות קריאה ובדיקת התשובה.

## 4. מסגרת עבודה: `create_deep_agent`
- מוסיף ל־`create_agent` תכנון (`write_todos`), כלי קבצים והאצלה לסוכני משנה (`task`). [lab4, docs-deepagents]
- Skill הוא תיקייה עם `SKILL.md`. בתחילת הריצה נטענים רק `name` ו־`description`; הקובץ המלא נקרא ב־`read_file` כשהוא רלוונטי. [lab4, docs-skills]
- בגרסה 0.6.8 מעבירים את תיקיית האב, `skills=["/skills/"]`. העברת תיקייה של Skill יחיד דורשת גרסה חדשה יותר. [docs-skills]
- `FilesystemBackend(root_dir=..., virtual_mode=True)` חוסם `..` ונתיבים מחוץ לשורש בכלי הקבצים המובנים בלבד. הוא אינו sandbox ואינו מגביל כלי Python שכתבנו. [docs-backends]
- מתאים למשימה רבת שלבים שמפיקה קבצים; מוגזם לשאלה קצרה עם כלי אחד או שניים. [lab4]
- באחריות המפתח: גבולות נתיבים, מגבלת קריאות, תוכן ה־Skill ובדיקת התוצר.

## מה המחולל המקורי עושה
`build_slide` יוצר `Presentation` חדש ושומר בכל קריאה, ולכן קריאה חוזרת לאותו קובץ דורסת אותו.
ה־Skill המקורי מורה במפורש על שקופית אחת. שניהם מוחלפים במטלה. [slide-kit, fleet-slide-skill]

## מעקב אחר מקור הקוד
בכל דוגמת קוד יש לציין אחד מאלה: `source` (קוד מהמקור), `adapted` (התאמה שלנו), `new` (דוגמה חדשה).
