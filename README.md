# مكتبة المعرفة الإسلامية السنية — Islam

**Comprehensive Sunni Islamic Knowledge Library in Arabic Markdown.**

مكتبة مفتوحة منظمة وقابلة للبحث لنصوص أهل السنة والجماعة باللغة العربية بصيغة Markdown، يتصدرها القرآن الكريم بأعلى درجات الضبط.

## المحتوى — Contents

| القسم | المنشور | ملاحظة |
|---|---|---|
| [القرآن الكريم](quran/README.md) | رواية حفص كاملة (١١٤ سورة، ٦٢٣٦ آية) + ملف كامل + بيانات وصفية | مطابق بايتيًا لنص Tanzil المثبّت ويُفحص آليًا. **قالون وورش غير متوفرتين** (تحتاجان إذن مجمع الملك فهد) |
| [العقيدة](aqeedah/introduction.md) | الطحاوية، الإبانة، مقالات الإسلاميين، لمعة الاعتقاد + صفحات تعريفية | لم يُقابل بالمطبوع؛ لم يُراجع علميًا |
| [الفقه](fiqh/README.md) | المالكي (الرسالة، مختصر خليل، المدونة، الدر الثمين)، الحنفي (القدوري)، الشافعي (أبو شجاع)، الحنبلي (زاد المستقنع) | «عمدة الفقه» محجوز |
| [الحديث](hadith/README.md) | البخاري، مسلم، أبو داود، الترمذي، النسائي، ابن ماجه، الموطأ | بلا أحكام المحققين المعاصرين؛ أحكام المؤلفين أنفسهم جزء من المتن |
| [التفسير](tafsir/README.md) | الجلالين | الطبري والقرطبي وابن كثير محجوزة؛ السعدي غير مستورد |
| [السيرة](seerah/README.md) | سيرة ابن هشام | |
| [التاريخ](islamic-history/README.md) | تاريخ الطبري، البداية والنهاية | |
| [التراجم](scholars/README.md) | سير أعلام النبلاء | |

## حالة كل عمل — Status of every work

لا توجد علامة واحدة اسمها «موثَّق». لكل عمل خمسة أبعاد مستقلة: **المصدر** (مثبّت على إيداع وبصمة)،
**الترخيص** (صريح، أو مُقيَّم بانتظار مراجعة قانونية)، **سلامة النص** (فحص آلي)، **المقابلة بالطبعة المطبوعة**،
و**المراجعة العلمية** — إضافة إلى حالة النشر: منشور، محجوز، غير مستورد، تحريري.

There is no single "verified" label. Every work has five independent dimensions and a publication state:
see **[CONTENT_STATUS.md](CONTENT_STATUS.md)** (generated from the register) and the rules in
[QUALITY_POLICY.md](QUALITY_POLICY.md). In short: the Hafs Quran is published under an explicit licence and is
byte-identical to its source; 23 classical works from OpenITI are published under a project assessment (made by AI agents, not yet
reviewed by a person) that is **not legal clearance**; they have not been compared with printed editions by a
person and have not been reviewed by a scholar; 4 works are quarantined; 6 are not imported.

## المصادر والتراخيص

المستودع **متعدد التراخيص**: القرآن (Tanzil، CC BY 3.0 نسخ حرفي فقط)، نصوص OpenITI (CC BY-NC-SA 4.0 — غير تجاري)، الشيفرة (MIT). التفاصيل في [LICENSES.md](LICENSES.md)، وكل عمل مسجل في [sources/source-register.json](sources/source-register.json) و[sources/bibliography.md](sources/bibliography.md).

## الفحص الآلي

```bash
python3 scripts/validate_quran.py     # بنية القرآن ونصه مقابل المصدر، وكل ملف مولد بايتًا ببايت
python3 scripts/validate_markdown.py  # صحة Markdown والروابط الداخلية
python3 scripts/check_sources.py      # الأدلة، قواعد النشر والحجز، بصمات الملفات
python3 scripts/check_duplicates.py   # لا نسخ مكررة
python3 scripts/verify_upstream.py    # إعادة اشتقاق كل نص منشور من ملف مصدره المثبّت (تنزيل)
python3 -m unittest discover -s tests # اختبارات العبث: كل فاحص يجب أن يفشل عند التلاعب
python3 scripts/release_gate.py v1.0.0 --skip-github  # معاينة بوابات الإصدار
```

هذه الفحوص معرّفة في GitHub Actions (`validate`، فحص إلزامي على `main`). **ملاحظة:** حتى 2026-12-19 لا يعمل GitHub Actions على هذا الحساب بسبب قفل في الفوترة؛ لم تُسجَّل أي نتيجة ناجحة على GitHub، والنتائج المحلية لا تحل محلها. انظر [CONTRIBUTING.md](CONTRIBUTING.md) و[ROADMAP.md](ROADMAP.md).
