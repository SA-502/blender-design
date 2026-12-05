# designs/ — مكتبة تصاميم Blender

كل تصميم في **مجلد مستقل وقائم بذاته**: له سكربت بناء، ملف `.blend`، صور، وشرح.
لا يوجد تداخل بين التصاميم، فتقدر تضيف أي عدد تريده داخل نفس الريبو.

```
designs/
├── README.md                 ← هذا الملف (فهرس + طريقة الإضافة)
├── _template/                ← قالب جاهز تنسخه لأي تصميم جديد
│   ├── build.py
│   └── README.md
├── 001_folk_house/           ← تصميم 001: بيت شعبي نجدي (المشهد الرئيسي)
│   ├── fh_build.py
│   ├── fh_render.py
│   ├── folk_house.blend          ← المشهد النهائي المدمج (52 أوبجكت)
│   ├── folk_house_source.blend   ← المصدر غير المدمج (لإعادة البناء)
│   ├── README.md
│   └── renders/
├── 002_folk_building/        ← تصميم 002: برج حصن + مجلس (مبنى شعبي ثانٍ)
│   ├── build.py
│   └── README.md
└── 003_folk_village/         ← تصميم 003: قرية كاملة (مسجد + سوق + بيوت)
    ├── build.py
    ├── merge_scene.py
    ├── pipeline.py
    ├── README.md
    └── renders/

└── godot/                    ← مشروع Godot 4 جاهز يفتح القرية (GLB) وتمشّ فيها
    ├── project.godot
    ├── village.tscn
    ├── fly_camera.gd
    └── folk_village.glb
```

> **مشروع Godot**: افتح `godot/project.godot` في Godot 4.4+ ثم `F5`. التحكم: زر يمين الماوس للنظر، WASD للحركة، Q/E صعود ونزول.

> 📒 **سجل التقدم**: كل خطوة بالتاريخ في [`PROGRESS.md`](PROGRESS.md).

## التصاميم الموجودة

| # | التصميم | المجلد | الملف | اللقطات |
|---|---------|--------|-------|---------|
| 001 | بيت شعبي نجدي (طين + حوش + نخيل) | `001_folk_house/` | `folk_house.blend` | — |
| 002 | برج حصن + مجلس مفتوح (يمين البيت) | `002_folk_building/` | `build.py` (إضافي) | — |
| 003 | **قرية شعبية**: مسجد بقبة ومئذنة + سوق 12 محلاً + 5 بيوت + بوابة وبئر | `003_folk_village/` | `folk_house.blend` (ناتج pipeline) | `003_folk_village/renders/final_street.png`, `final_aerial.png`, `final_souq.png`, `final_mosque.png`, `final_over.png`, `final_house.png` |
| 004 | بيت شعبي نجدي — النسخة 2 بعد التحسين (رمال، إطارات حجرية، تفاصيل حول البيت) | `004_folk_house_v2/` | `folk_house_v2.blend` (مضغوط ~41MB) + `folk_house_v1.blend` | `004_folk_house_v2/renders/final_before.png`, `final_after.png` |
| 005 | أنيميشن منتج: مقص يتفكّك ويتركّب ويدور | `005_scissors_animation/` | `scissors_project.blend` | `005_scissors_animation/renders/final_cycles.mp4`, `final_eevee.mp4` |
| 006 | خط الرندر على كرت الشاشة: سيرفر هوستنجر يدير كرت RTX 5090 مستأجر (أسعار، قواعد، طريقة الشغل) | `006_gpu_render_pipeline/` | `server/run_job.sh` | — |
| 007 | عالم الزومبي 3D (Gravewave): واقعي + كرتوني، زومبي بهيكل عظمي وحركة حقيقية (CMU mocap) | `007_zombie_world/` | `scripts/zworld.py`, `scripts/zombie_mocap.py` | `007_zombie_world/renders/zombie_realistic.png`, `zombie_cartoon.png`, `procedural_walk_strip.png` |
| 008 | فيلم قصير "عام 2040": المدن تطفي إلا بيت شمسي واحد (قصة + ستوري بورد) | `008_film_2040/` | — | — |

> التصميم القادم يبدأ من **009**. الترقيم إجباري وثلاث خانات دائماً (`007_...`) حتى يبقى الترتيب الأبجدي صحيحاً.
> 001/002/003 **مبنية كلها في مشهد واحد** يمثّل القرية النهائية؛ و002 و003 سكربتات إضافية تُنفَّذ فوق مشهد 001.
> المشهد النهائي **مدمج** (52 أوبجكت بدل 2277) ليعمل الرندر وأداء اللعبة؛ المصدر غير المدمج محفوظ في `folk_house_source.blend`.

## كيف تضيف تصميم جديد؟ (3 خطوات)

1. انسخ القالب باسم وصفي مرقّم:
   ```powershell
   Copy-Item -Recurse designs\_template designs\002_my_design
   ```
2. عدّل `designs\002_my_design\build.py` (المقاسات، الهندسة، الخامات) ثم شغّله داخل Blender —
   السكربت يحفظ `.blend` بنفس المجلد تلقائياً.
3. أضف سطراً في جدول "التصاميم الموجودة" أعلاه.

## قواعد متّبعة (تخلي المكتبة نظيفة)

- **مجلد لكل تصميم** باسم `NNN_اسم_قصير` بثلاث خانات (001، 002، 010…) — لا تضع ملفات تصميم في جذر `designs/`.
- **السكربت هو المصدر الحقيقي**: `build.py` يجب أن يعيد بناء المشهد من الصفر عند تشغيله
  (`reset_scene()` في بدايته)، لأن `.blend` ملف كبير ويصعب مراجعته.
- **الصور في `renders/`** فقط: النهائية `final_*.png`، والتجارب `prev_*.png` (امسحها عند التسليم).
- **`.blend1`** = نسخة احتياطية تلقائية من Blender؛ تُحذف قبل المشاركة.
- كل تصميم ~0.5MB لملف `.blend` + الصور. رندر 1920×1080 ≈ 2.4MB، فلا تترك عشرات الصور التجريبية.
- المسارات داخل السكربتات نسبية (`os.path.dirname(__file__)`) فلا يهم مكان المجلد.
- `_template/` و`_shared/` محجوزة — لا تضع فيهما تصميماً.

## ملاحظات

- الريبو الحالي **ليس** مستودع Git. لو تبي تتبّع النسخ والرجوع لأي تعديل، أقدر أشغّل `git init`
  وأضيف `.gitignore` يستثني `*.blend1` ومجلد `renders/prev_*`.
- مجلد `art/` في جذر الريبو قديم (بوسترات سابقة) وقواعد مختلفة — لا تخلط معه.
