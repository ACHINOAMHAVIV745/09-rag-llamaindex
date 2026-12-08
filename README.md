# RAG על קבצי התיעוד של כלי Agentic Coding

מערכת RAG שסורקת את קבצי ה-md שכלי Agentic Coding (כמו Kiro ו-GitHub Copilot) שומרים בפרויקט,
מאגדת אותם לשכבת ידע אחת, ומאפשרת לשאול עליהם שאלות בצ'אט.

המטרה: לעזור למתכנתים להבין על מה כלי ה-AI מתבססים כשהם מקבלים החלטות,
ולעזור למצטרפים חדשים לצוות להבין "מה הולך פה" בלי לקרוא את כל הקבצים.

## סטאק טכנולוגי

| רכיב | תפקיד |
|---|---|
| **LlamaIndex** | טעינה, חיתוך, אינדוקס, אחזור, Workflow |
| **Cohere** | Embeddings (`embed-multilingual-v3.0`) ו-LLM (`command-a-03-2025`) |
| **Pinecone** | מסד נתונים וקטורי |
| **Gradio** | ממשק צ'אט |

## מקורות הנתונים

| כלי | תיקייה | מקור |
|---|---|---|
| Kiro | `data/kiro/` | קבצי steering מהריפו [spirit-of-kiro](https://github.com/kirodotdev/spirit-of-kiro/tree/main/.kiro/steering) |
| GitHub Copilot | `data/copilot/` | קבצים שנכתבו ידנית במבנה של Copilot (`copilot-instructions.md`, `*.instructions.md`) על פרויקט לדוגמה (TaskFlow) |

> הערה: קבצי Copilot נכתבו ידנית במבנה של הכלי (כפי שהמטלה מאפשרת), ולא נוצרו על ידי Copilot עצמו.
> הם כוללים בכוונה החלטות עם תאריכים, החלטות שהוחלפו, שינויים ב-DB ואזהרות, כדי לבדוק את שלב ג'.

## מבנה הפרויקט

```
├── data/                  # קבצי md, תיקייה לכל כלי
│   ├── kiro/
│   └── copilot/
├── structured/
│   └── items.json         # פריטים מובנים שחולצו (נוצר ע"י extract.py)
├── prepare.py             # טעינה, חיתוך, Embedding ושמירה ל-Pinecone
├── extract.py             # חילוץ החלטות / כללים / אזהרות ל-JSON
├── schema.py              # סכמת הפריטים + סכמת השאילתה המובנית
├── structured_store.py    # הרצת שאילתה מובנית על ה-JSON
├── workflow.py            # ה-Workflow (Steps + Events + Router)
├── app.py                 # ממשק Gradio
├── create_index.py        # יצירת האינדקס ב-Pinecone (פעם אחת)
├── draw_flow.py           # ציור תרשים הזרימה
├── workflow_flow.html     # תרשים הזרימה (פותחים בדפדפן)
├── lib/                   # קבצי JS שהתרשים צריך (נוצרו אוטומטית)
└── TEST_RESULTS.md        # תוצאות בדיקה של 9 שאלות
```

## התקנה והרצה

### 1. התקנת חבילות
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. מפתחות API
יוצרים קובץ `.env` בתיקייה הראשית:
```
COHERE_API_KEY=...
PINECONE_API_KEY=...
```

### 3. הרצה (לפי הסדר)
```bash
python create_index.py   # פעם אחת: יוצר אינדקס 'first' ב-Pinecone (1024, cosine)
python prepare.py        # טעינה, חיתוך, Embedding ושמירה ל-Pinecone
python extract.py        # חילוץ פריטים מובנים ל-structured/items.json
python app.py            # פותח צ'אט בכתובת http://127.0.0.1:7860
```

> הקוד משתמש ב-`truststore` כדי ש-Python ישתמש בתעודות של מערכת ההפעלה.
> זה נדרש ברשתות עם סינון שעובר על תעבורת HTTPS.

## ארכיטקטורה

### שלב א' - חיפוש סמנטי
- **Loading:** `SimpleDirectoryReader` לכל תיקיית כלי, עם metadata של `tool`.
- **Chunking:** `MarkdownNodeParser` (חיתוך לפי כותרות, שומר `header_path`) ואחריו `SentenceSplitter` לסעיפים ארוכים.
- **Embedding:** Cohere `embed-multilingual-v3.0`, כדי לתמוך בשאלות בעברית.
- **Indexing:** `VectorStoreIndex` על Pinecone, עם metadata: כלי, קובץ, כותרת, תאריך שינוי.
- **Retrieve → Postprocess → Synthesize:** Retriever (top 5), סינון לפי ציון דמיון (סף 0.3), Response Synthesizer.
  בגרסת ה-MVP הסינון נעשה עם `SimilarityPostprocessor`. ב-Workflow הוא עבר לתוך ה-Step `evaluate`, כי שם הציון גם מחליט על המשך הזרימה (תשובה או ניסיון חוזר).

### שלב ב' - Workflow מבוסס אירועים
הקוד בנוי כ-`Workflow` של LlamaIndex. כל Step מקבל Event ומחזיר Event שקובע את הצעד הבא.

תרשים הזרימה: [`workflow_flow.html`](workflow_flow.html)

| Step | קלט | פלט אפשרי | LLM? |
|---|---|---|---|
| `validate_query` | `StartEvent` | `RouteEvent` / `StopEvent` (שאלה ריקה) | ❌ |
| `route` | `RouteEvent` | `QueryEvent` / `StructuredQueryEvent` | ✅ |
| `retrieve` | `QueryEvent` | `RetrievedEvent` | ❌ |
| `evaluate` | `RetrievedEvent` | `SynthesizeEvent` / `RetryEvent` / `StopEvent` | ❌ |
| `rewrite_query` | `RetryEvent` | `QueryEvent` | ✅ |
| `synthesize` | `SynthesizeEvent` | `StopEvent` | ✅ |
| `structured_query` | `StructuredQueryEvent` | `StructuredResultEvent` / `QueryEvent` (אין תוצאות) | ✅ |
| `structured_answer` | `StructuredResultEvent` | `StopEvent` | ✅ |

**ולידציות:**
- שאלה ריקה או קצרה מדי: עוצרים לפני כל קריאה לשירות.
- אין תוצאות או ציון התאמה נמוך: מנסחים את השאלה מחדש ומחפשים שוב (ניסיון אחד נוסף).
- שליפה מובנית שלא מצאה פריטים: חוזרים לחיפוש סמנטי.

### שלב ג' - Data Extraction ו-Router
- **סכמה** (`schema.py`): שלושה סוגי פריטים: `decisions`, `rules`, `warnings`. לכל אחד יש שדות תוכן, `date`, ומקור (כלי, קובץ, כותרת).
- **חילוץ** (`extract.py`): כל סעיף נשלח ל-LLM דרך `LLMTextCompletionProgram`. הסכמה נשלחת בתוך ה-Prompt, והתשובה נבדקת מול מודל Pydantic. המקור מתווסף בקוד ולא ע"י ה-LLM. התוצאה נשמרת ב-`structured/items.json` (45 החלטות, 18 כללים, 7 אזהרות).
- **Router:** `LLMSingleSelector` בוחר בין `semantic` ל-`structured` לפי תיאור כל מסלול.
- **שאילתה מובנית:** ה-LLM מתרגם את השאלה ל-`StructuredQuery` (סוג פריט, מילת מפתח, חומרה, טווח ימים, האם רק העדכני), והשאילתה רצה ב-Python רגיל על ה-JSON.
- **עדכניות וזמן:** במיון לפי עדכניות, פריט עם תאריך שכתוב בטקסט קודם לפריט שתאריכו נלקח מהקובץ. סינון לפי טווח זמן ("בשבוע האחרון") חל רק על פריטים עם תאריך מפורש.

## דוגמאות לשאלות (נבדקו)

| שאלה | מסלול | תשובה |
|---|---|---|
| How do I run the project? | semantic | שלבי ההרצה של TaskFlow |
| What is Spirit of Kiro? | semantic | תיאור המשחק |
| List all the warnings in the project. | structured | כל 7 האזהרות, ממוינות לפי תאריך |
| What is the current RTL guideline? | structured | רק Tailwind logical properties (2026-11-25) |
| What was marked as sensitive in the last week? | structured | 2 אזהרות (12-01, 12-03) |
| What is the primary color? | semantic | Teal `#0F766E`, במקום Blue |
| Which fields were added or removed from tables? | structured | `due_date`, `task_comments` נוספו; `priority_label` הוסר |
| מה הצבע העיקרי שנבחר לעיצוב? | semantic | תשובה נכונה בעברית |

בכל תשובה מוצגים המקורות (כלי, קובץ, כותרת) והמסלול שנבחר (`route`).
פירוט מלא, כולל התקלות והתיקונים: [`TEST_RESULTS.md`](TEST_RESULTS.md)

## מגבלות ידועות

- **שני פרויקטים שונים בנתונים:** קבצי Kiro מתעדים משחק (Spirit of Kiro), וקבצי Copilot מתעדים את TaskFlow. שאלה עמומה כמו "how do I run the project?" עלולה לערבב ביניהם.
- **שאלות "מה חוזר בכמה מסמכים":** אין מנגנון שסופר הופעות של נושא בין קבצים. התשובה נשענת על החיפוש הסמנטי, ולכן היא לא אמינה לנושאים פחות בולטים.
- **כפילויות:** אותו פריט שכתוב בשני קבצים נשמר פעמיים (למשל אזהרת `JWT_SECRET`).
- **פריטים בלי תאריך:** לא נכנסים לשאלות עם טווח זמן, גם אם הם חדשים בפועל.
- **אין סנכרון אוטומטי:** כשקבצי ה-md משתנים, צריך להריץ שוב את `prepare.py` ואת `extract.py`.
- **מפתח ניסיון של Cohere:** עד 20 קריאות בדקה ו-1000 בחודש. כל שאלה צורכת 2–4 קריאות.

## דיון: החלטות תכנון בשלב ב'

**איך מחלקים ל-Steps?**
כל Step עושה פעולה אחת עם קלט ופלט ברורים. נקודה שבה הזרימה צריכה להתפצל (למשל "התוצאות מספיק טובות?") היא Step נפרד, כי היא מחליטה מה הצעד הבא.

**האם Step חייב לכלול קריאה ל-LLM?**
לא. `validate_query`, `retrieve` ו-`evaluate` לא קוראים ל-LLM בכלל. בדיקות פשוטות עדיף לעשות בקוד: זה מהיר, זול וצפוי.

**האם נדרש לנהל State?**
כן. אחרי ניסוח מחדש של השאלה, שלב הניסוח הסופי צריך את השאלה **המקורית** של המשתמש. בנוסף, צריך לספור ניסיונות כדי לא להיכנס ללולאה.

**מה ב-Event ומה ב-State?**
- **Event:** מה שהצעד הבא צריך עכשיו (השאלה לחיפוש, ה-nodes שנמצאו, סיבת הניסיון החוזר).
- **State** (`ctx.store`): מה שכמה צעדים צריכים לאורך כל הריצה (השאלה המקורית, מספר ניסיונות, המסלול שנבחר).

## רפלקציה

**על אילו שאלות ה-Agent עדיין לא מצליח לענות?**
שאלות שדורשות השוואה או ספירה בין מסמכים, כמו "איזו מגבלה חוזרת בכמה מסמכים". בבדיקה התשובה יצאה נכונה (מגבלת 10MB), אבל רק כי הנושא בולט. המערכת לא באמת יודעת לספור הופעות.
גם שאלות על פריטים שאין להם תאריך בטקסט, כשהשאלה מוגבלת בזמן.

**האם ה-Router מזהה נכון מתי להפעיל כל סוג חיפוש?**
ברוב המקרים כן: שאלות רשימה ("כל האזהרות") ושאלות זמן ("בשבוע האחרון") הלכו ל-structured, ושאלות הסבר ("איך מריצים") הלכו ל-semantic.
אבל לא תמיד: "What is the primary color?" ו"מה הצבע העיקרי" הלכו ל-semantic, אף שציפיתי ל-structured. התשובה בכל זאת יצאה נכונה, כי הסעיף על הצבע החדש מזכיר במפורש שהוא מחליף את הקודם.

**באילו סוגי שאלות או ניסוחים ה-Agent נופל?**
- ניסוח עמום כמו "the project", כשיש בנתונים שני פרויקטים.
- מילים שמתארות את **סוג** הפריט ולא את הנושא שלו. "sensitive" נשלח בהתחלה כמילת מפתח לסינון, ומכיוון שאף אזהרה לא מכילה את המילה, התקבלו 0 תוצאות.
- ה-LLM מפרש מילים באופן מילולי. כשקיבל את האזהרות הנכונות, הוא ענה "nothing was marked as sensitive", כי לא ידע שאזהרה = רגיש, עד שהוספתי לו את ההגדרה.

**מה הייתי מוסיפה או משדרגת?**
- סנכרון אוטומטי: לזהות קובץ md ששונה (לפי ה-hash שכבר נשמר ב-JSON) ולעדכן רק אותו.
- איחוד כפילויות בחילוץ.
- מנגנון שסופר הופעות של נושא בין קבצים, לשאלות מסוג "מה חוזר".
- בחירת פרויקט (סינון לפי metadata) כשיש כמה פרויקטים בנתונים.
- להחזיר את `SimilarityPostprocessor` כרכיב נפרד ב-Workflow.

**האם שינוי קטן שינה משמעותית את איכות התפקוד?**
כן, כמה פעמים:
- **מודל ה-Embedding:** הנתונים נשמרו עם `embed-english-v3.0` והשאלות עם `embed-multilingual-v3.0`. ציוני הדמיון היו 0.03 והמערכת לא מצאה כלום. אחרי שיישרתי את שני הצדדים לאותו מודל, הציונים עלו ל-0.44–0.66.
- **אותיות גדולות:** ה-LLM החזיר `HIGH` במקום `high`, הסכמה דחתה את זה, והאזהרה הכי חשובה (JWT) לא נשמרה. validator שמוריד לאותיות קטנות פתר את זה.
- **ניסוח ה-Prompt לחילוץ:** בהתחלה רוב האזהרות סווגו ככללים (3 אזהרות). אחרי שהוספתי הסבר מתי משהו הוא אזהרה, היו 7.
- **מיון לפי תאריך:** כלל בלי תאריך קיבל את תאריך הקובץ ו"ניצח" את ההחלטה העדכנית האמיתית. שינוי במיון, שמקדים תאריכים מפורשים, תיקן את התשובה על RTL.
- **שינויים אצל ספק ה-API:** המודל `command-r-plus` וה-Generate API של Cohere הוסרו, והקוד נכשל עד שהחלפתי למודל ול-API עדכניים.
