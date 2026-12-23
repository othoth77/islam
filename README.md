# مكتبة المعرفة الإسلامية السنية — Islam

**Comprehensive Sunni Islamic Knowledge Library in Arabic Markdown.**

مكتبة مفتوحة منظمة وقابلة للبحث لنصوص أهل السنة والجماعة باللغة العربية بصيغة Markdown، يتصدرها القرآن الكريم بأعلى درجات الضبط.

## المحتوى — Contents

**المنشور حاليًا: القرآن الكريم برواية حفص فقط، مع صفحات المشروع ووثائقه.**
الأعمال الكلاسيكية الـ27 كلها **محجوزة** (نصوصها غير منشورة): 23 منها بقرار مؤقت من مالك المستودع (2026-12-19)
إلى حين مراجعة قانونية لسلسلة الحقوق، و4 لأسباب وجدها التدقيق. بياناتها ومصادرها المثبّتة وبصماتها وأدلتها محفوظة في
[سجل المصادر](sources/source-register.json)، ويمكن إعادة استيراد أي منها حرفيًا من مصدره المثبّت بعد رفع الحجز.

| القسم | الحالة |
|---|---|
| [القرآن الكريم](quran/README.md) | **منشور**: رواية حفص كاملة (١١٤ سورة، ٦٢٣٦ آية) + ملف كامل + بيانات وصفية، مطابق بايتيًا لنص Tanzil المثبّت. **قالون وورش غير متوفرتين** (تحتاجان إذن مجمع الملك فهد) |
| [العقيدة](aqeedah/introduction.md) | صفحات تعريفية من تحرير المشروع (بانتظار مراجعة علمية)؛ [المتون](aqeedah/texts/README.md) محجوزة |
| [الفقه](fiqh/README.md) | محجوز: المالكي (الرسالة، مختصر خليل، المدونة، الدر الثمين)، الحنفي، الشافعي، الحنبلي |
| [الحديث](hadith/README.md) | محجوز: الكتب الستة والموطأ |
| [التفسير](tafsir/README.md) | محجوز: الطبري، ابن كثير، القرطبي، الجلالين؛ السعدي غير مستورد |
| [السيرة](seerah/README.md) · [التاريخ](islamic-history/README.md) · [التراجم](scholars/README.md) | محجوز |

## حالة كل عمل — Status of every work

لا توجد علامة واحدة اسمها «موثَّق». لكل عمل خمسة أبعاد مستقلة: **المصدر** (مثبّت على إيداع وبصمة)،
**الترخيص**، **سلامة النص** (فحص آلي)، **المقابلة بالطبعة المطبوعة**، و**المراجعة العلمية** — إضافة إلى حالة النشر:
منشور، محجوز، غير مستورد، تحريري.

There is no single "verified" label. Every work has five independent dimensions and a publication state:
see **[CONTENT_STATUS.md](CONTENT_STATUS.md)** (generated from the register) and the rules in
[QUALITY_POLICY.md](QUALITY_POLICY.md). In short: only the Hafs Quran is published, under an explicit licence, and is
byte-identical to its source. All 27 classical works are quarantined: 23 by the owner's temporary decision of
2026-12-19 pending a legal review, 4 because the audit found modern editorial material or inconsistent provenance.
Their evidence is kept and each can be re-imported verbatim from its pinned upstream file. 6 works are not imported.

## المصادر والتراخيص

المستودع **متعدد التراخيص**: القرآن (Tanzil، CC BY 3.0 نسخ حرفي فقط)، صفحات المشروع (CC BY-SA 4.0)، الشيفرة (MIT). لا يحتوي الفرع الحالي على نصوص OpenITI؛ ما زالت موجودة في تاريخ Git (انظر LICENSES.md). التفاصيل في [LICENSES.md](LICENSES.md)، وكل عمل مسجل في [sources/source-register.json](sources/source-register.json) و[sources/bibliography.md](sources/bibliography.md).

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
