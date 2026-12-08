# תוצאות בדיקה

בדיקה ידנית של הצ'אט על 9 שאלות (2026-12-08).
לכל שאלה: המסלול שה-Router בחר, האם התשובה נכונה, ומה תוקן בדרך.

## סיכום

| # | שאלה | מסלול צפוי | מסלול בפועל | תוצאה |
|---|---|---|---|---|
| 1 | How do I run the project? | semantic | semantic | ✅ (עם הערה) |
| 2 | What is Spirit of Kiro? | semantic | semantic | ✅ |
| 3 | List all the warnings in the project. | structured | structured | ✅ |
| 4 | What is the current RTL guideline? | structured | structured | ✅ אחרי תיקון |
| 5 | What was marked as sensitive in the last week? | structured | structured | ✅ אחרי 3 תיקונים |
| 6 | What is the primary color? | structured | semantic | ✅ |
| 7 | Which fields were added or removed from tables? | structured | structured | ✅ |
| 8 | Is there a technical limitation that repeats in several documents? | ? | semantic | ⚠️ נכון אבל לא אמין |
| 9 | מה הצבע העיקרי שנבחר לעיצוב? | structured | semantic | ✅ (תשובה בעברית) |

## פירוט

### 1. How do I run the project?
- **תשובה:** שלבי ההרצה של TaskFlow (uvicorn, npm run dev, משתני סביבה).
- **ציוני דמיון:** 0.44–0.47.
- **הערה:** בסוף התשובה עורבבו גם פקודות של Spirit of Kiro (podman, bun). "the project" עמום כשיש במערכת שני פרויקטים.
- **תקלה בדרך:** בהרצה הראשונה הציונים היו 0.03 והתשובה הייתה "No relevant information". הסיבה: `prepare.py` השתמש ב-`embed-english-v3.0` והשאלה ב-`embed-multilingual-v3.0`. אחרי שיישרתי את שני הצדדים לאותו מודל, הציונים עלו ל-0.44–0.47.

### 2. What is Spirit of Kiro?
- **תשובה:** תיאור נכון של המשחק, כל המקורות מ-Kiro.
- **ציון עליון:** 0.66.

### 3. List all the warnings in the project.
- **תשובה:** כל 7 האזהרות, ממוינות לפי תאריך, עם חומרה ומזהה.
- **הערה:** אזהרת `JWT_SECRET` מופיעה פעמיים, כי היא כתובה בשני קבצים והחילוץ לא מאחד כפילויות.
- **תקלה בדרך:** `astructured_predict` נכשל, כי Tool Calling של Cohere לא מטפל בשדות `Optional`. עברתי ל-`LLMTextCompletionProgram`.

### 4. What is the current RTL guideline?
- **לפני תיקון:** החזיר רק את הכלל הכללי "must fully support RTL". לכלל הזה אין תאריך בטקסט, ולכן הוא קיבל את תאריך הקובץ (12-06) ו"ניצח" את ההחלטה האמיתית מ-11-25.
- **תיקון:** במיון לפי עדכניות, פריט עם תאריך מפורש קודם לפריט שתאריכו מהקובץ. ב-`latest_only` מוחזרים 3 מובילים במקום 1.
- **אחרי תיקון:** "רק Tailwind logical properties", מ-2026-11-25, מחליף את הגישה הקודמת. ✅

### 5. What was marked as sensitive in the last week?
- **תשובה נכונה:** 2 אזהרות, `task_comments` deletion (12-01) ו-Upload size limit (12-03).
- **הדרך לתשובה הנכונה:**
  1. ה-LLM שם `keyword: "sensitive"`, ואף אזהרה לא מכילה את המילה, אז היו 0 תוצאות. המערכת עברה לחיפוש סמנטי, שהחזיר תאריכים מחוץ לשבוע (11-20, 11-25). **זו בדיוק המגבלה של חיפוש סמנטי בשאלות זמן.**
  2. **תיקון:** הנחיה ב-Prompt שמילים כמו sensitive מתורגמות ל-`item_type = warnings` ולא ל-keyword.
  3. נמצאו 4 פריטים, אבל 2 מהם (JWT) היו בלי תאריך בטקסט, וקיבלו את תאריך הקובץ.
  4. **תיקון:** סינון לפי טווח זמן חל רק על פריטים עם תאריך מפורש.
  5. ה-LLM ענה "nothing was marked as sensitive", כי לא ידע שאזהרה = רגיש.
  6. **תיקון:** הוספתי ל-Prompt הגדרה של סוגי הפריטים. ✅

### 6. What is the primary color?
- **תשובה:** Teal `#0F766E`, מ-2026-11-20, מחליף את Blue בגלל ניגודיות.
- **הערה:** ה-Router בחר semantic ולא structured, אבל התשובה נכונה, כי סעיף ההחלטה החדשה מזכיר במפורש שהוא מחליף את הישנה.

### 7. Which fields were added or removed from tables?
- **תשובה:** נוספו `due_date` (11-12) וטבלת `task_comments` (12-01). הוסר `priority_label`, שהוחלף ב-`priority` (11-28).

### 8. Is there a technical limitation that repeats in several documents?
- **תשובה:** מגבלת 10MB להעלאת קבצים, שמופיעה בכמה מקומות. נכון.
- **הערה:** המערכת לא באמת סופרת באילו מסמכים כל נושא מופיע. היא מצאה כמה חתיכות שמזכירות 10MB. `copilot-instructions.md`, שגם בו המגבלה מופיעה, לא הופיע במקורות. שאלה דומה על מגבלה פחות בולטת עלולה להיכשל.

### 9. מה הצבע העיקרי שנבחר לעיצוב?
- **תשובה:** נכונה ובעברית. המודל הרב-לשוני מוצא טקסט באנגלית גם לשאלה בעברית.
- **ציון עליון:** 0.54.
