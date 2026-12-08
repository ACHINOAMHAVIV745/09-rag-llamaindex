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
└── workflow_flow.html     # תרשים הזרימה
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
- **Retrieve → Postprocess → Synthesize:** Retriever (top 5), `SimilarityPostprocessor` (סף 0.3), Response Synthesizer.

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
- **חילוץ** (`extract.py`): כל סעיף נשלח ל-LLM עם `structured_predict` והסכמה. המקור מתווסף בקוד ולא ע"י ה-LLM. התוצאה נשמרת ב-`structured/items.json`.
- **Router:** `LLMSingleSelector` בוחר בין `semantic` ל-`structured` לפי תיאור כל מסלול.
- **שאילתה מובנית:** ה-LLM מתרגם את השאלה ל-`StructuredQuery` (סוג פריט, מילת מפתח, חומרה, טווח ימים, האם רק העדכני), והשאילתה רצה ב-Python רגיל על ה-JSON.

## דוגמאות לשאלות

**חיפוש סמנטי:**
- איך מריצים את המערכת?
- באילו טכנולוגיות משתמש צד השרת?
- מה ה-game loop של Spirit of Kiro?

**שליפה מובנית:**
- תן לי רשימה של כל ההחלטות הטכניות שהתקבלו בפרויקט.
- מה ההנחיה העדכנית לגבי שימוש ב-RTL בממשק?
- אילו דברים סומנו כרגישים בשבוע האחרון?
- מה הצבע העיקרי שנבחר לעיצוב?
- אילו שדות נוספו או הוסרו מטבלאות קיימות?

בכל תשובה מוצגים המקורות (כלי, קובץ, כותרת) והמסלול שנבחר (`route`).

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

<!-- למלא אחרי בדיקת המערכת -->

**על אילו שאלות ה-Agent עדיין לא מצליח לענות?**

**האם ה-Router מזהה נכון מתי להפעיל כל סוג חיפוש?**

**באילו סוגי שאלות או ניסוחים ה-Agent נופל?**

**מה הייתי מוסיפה או משדרגת?**

**האם שינוי קטן שינה משמעותית את איכות התפקוד?**
