# Smart Poultry Guardian: farmer's manual / دليل المربّي

English first, Arabic below (القسم العربي في الأسفل). Two pages. For installation and repairs, see
[`HANDOVER.md`](HANDOVER.md) and [`wiring/guide.md`](wiring/guide.md).

> The Arabic text should be read by a native speaker on the farm before the pilot.

---

## English

### What the system does for you

* It keeps the **fan** at the speed your chicks need for their age, using temperature **and** humidity.
* A **camera** watches the flock. If the chicks crowd together, spread to the walls or pant, the system
  adjusts the fan and tells you.
* If **one chick** behaves differently from the others, you get a photo with the chick in a red box and a
  short clip. **Only you decide** if it is sick. The system never names a disease.
* If anything breaks (fan, power, sensor, the farm box), you get a **notification**, and an **SMS** if you
  do not react within 2 minutes or if the internet is down.
* The system does **not** control the heat lamp or heater. Those stay on the farm's own thermostat.

### The app, tab by tab

| Tab | What you see | What you do |
|---|---|---|
| **Live** | felt temperature, air temperature, humidity, fan speed, the chicks from the camera | Tap **Why?** to read, in plain words, why the fan is at this speed |
| **Camera** | the pen, with each chick boxed (button to hide the boxes) and the flock's behaviour | Check the chicks without walking to the pen |
| **Alerts** | everything that needs you (filter **Needs you**) | Tap an alert, then **Acknowledge**, then **Confirm** or **False alarm** |
| **History** | temperature, humidity, fan and behaviour over 6 h, 24 h or 7 days | See if the night was good |
| **Control** | the fan's speed | **Set manual speed**, or **Back to AUTO** |
| **Assistant** | ready answers to "What should I do now?" for the alert on screen, read aloud | Follow the steps; it can never move the fan |

**Farm status** (top bar) shows the farm box, sensors, fan, battery and camera. The menu changes the
language (العربية / English), the theme, and signs you out.

### When an alert comes

1. **Open it** and read the steps (or open the **Assistant** tab and tap the read-aloud button).
2. **Acknowledge** it when you are on it. This stops the SMS reminders.
3. For a camera alert: open **Clip and timeline**, look at the chick in red, then at the pen.
   Tap **Confirm** if something is wrong, **False alarm** if not. Your answer makes detection better.

| Alert | Go to the pen? | First thing to do |
|---|---|---|
| Fan stopped | **Now** | Check the fan's supply, fuse and blades; open the vents if it is hot |
| Heat emergency | **Now** | Open vents, shade the pen, fill the drinkers, raise or switch off the heat lamp |
| Cold emergency | **Now** | Check the heat lamp (the system does not heat), close draughts |
| Heat or cold stress | Soon | The fan already reacts; check drinkers and the heat lamp |
| Farm box silent / backup thermostat in charge | Soon | The controller runs the fan on its own; check the farm box's power and cable |
| Chick behaving differently | When you can | Look at the clip, then the chick; separate it and call the vet if it looks sick |
| Battery low / power loss | Today | Check the charger and the mains |
| SMS unavailable | Today | Check the gateway phone: on, on the farm Wi-Fi, with credit |

### Manual control

**Control → Set manual speed** asks you to confirm, then shows the speed asked and the speed applied.
For safety the fan **never goes below minimum ventilation**, and when the air is colder than the
chicks need it stays at minimum even in manual. When you are done: **Back to AUTO**.
If your phone has no connection, commands are disabled (a banner says so): nothing is queued to
move the fan later.

### If the internet or the farm box is down

The controller in the pen keeps the fan running on a simple thermostat by itself and sends SMS
directly through the gateway phone. Keep the gateway phone charged, on the farm Wi-Fi, with credit.

### Try it without a farm

On the sign-in screen tap **Try the demo farm**: a simulated day, two minutes per second, with a fan
failure, an alert and a camera alert. No real data.

---

<div dir="rtl" lang="ar">

## العربية

### ماذا يفعل النظام من أجلك

* يُبقي **المروحة** على السرعة التي تحتاجها الكتاكيت حسب عمرها، اعتمادًا على الحرارة **و**الرطوبة.
* **كاميرا** تراقب القطيع. إذا تجمّعت الكتاكيت أو ابتعدت نحو الجدران أو لهثت، يعدّل النظام المروحة ويُعلمك.
* إذا تصرّف **كتكوت واحد** بشكل مختلف عن الآخرين، تصلك صورة يظهر فيها داخل مربّع أحمر مع مقطع قصير. **أنت وحدك من يقرّر** إن كان مريضًا. النظام لا يذكر اسم أي مرض أبدًا.
* إذا تعطّل شيء (المروحة، الكهرباء، المستشعر، صندوق المزرعة) يصلك **إشعار**، ثم **رسالة نصية** إن لم تستجب خلال دقيقتين أو إن انقطع الإنترنت.
* النظام **لا** يتحكم في مصباح التدفئة أو المدفأة، فهي تبقى على منظّم الحرارة الخاص بالمزرعة.

### التطبيق، تبويبًا بتبويب

| التبويب | ما تراه | ما تفعله |
|---|---|---|
| **مباشر** | الحرارة المحسوسة، حرارة الهواء، الرطوبة، سرعة المروحة، الكتاكيت من الكاميرا | اضغط **لماذا؟** لتقرأ بكلمات بسيطة سبب سرعة المروحة |
| **الكاميرا** | الحظيرة وكل كتكوت داخل مربّع (زر لإخفاء المربعات) وسلوك القطيع | راقب الكتاكيت دون الذهاب إلى الحظيرة |
| **التنبيهات** | كل ما يحتاج إليك (المرشّح **تحتاج إليك**) | اضغط على التنبيه ثم **تم الاطلاع** ثم **تأكيد** أو **إنذار كاذب** |
| **السجل** | الحرارة والرطوبة والمروحة والسلوك خلال 6 ساعات أو 24 ساعة أو 7 أيام | تأكّد أن الليلة مرّت بخير |
| **التحكم** | سرعة المروحة | **ضبط السرعة يدويًا** أو **العودة إلى التلقائي** |
| **المساعد** | أجوبة جاهزة على سؤال "ماذا أفعل الآن؟" للتنبيه الظاهر، مع قراءة بصوت عالٍ | اتّبع الخطوات؛ المساعد لا يستطيع تحريك المروحة أبدًا |

**حالة المزرعة** (الشريط العلوي) تعرض صندوق المزرعة والمستشعرات والمروحة والبطارية والكاميرا. من القائمة تغيّر اللغة (العربية / English) والمظهر، وتسجّل الخروج.

### عندما يصلك تنبيه

1. **افتحه** واقرأ الخطوات (أو افتح تبويب **المساعد** واضغط زر القراءة بصوت عالٍ).
2. اضغط **تم الاطلاع** عندما تتكفّل به، فتتوقف رسائل التذكير النصية.
3. لتنبيه الكاميرا: افتح **المقطع وتسلسل الأحداث**، انظر إلى الكتكوت داخل المربّع الأحمر ثم إلى الحظيرة. اضغط **تأكيد** إن كان هناك خلل، أو **إنذار كاذب** إن لم يكن. جوابك يحسّن الاكتشاف.

| التنبيه | هل أذهب إلى الحظيرة؟ | أول ما تفعله |
|---|---|---|
| توقّف المروحة | **الآن** | تحقّق من تغذية المروحة والمصهر والشفرات، وافتح فتحات التهوية إن كان الجو حارًا |
| حرارة خطيرة | **الآن** | افتح فتحات التهوية، ظلّل الحظيرة، املأ المشارب، ارفع مصباح التدفئة أو أطفئه |
| برد خطير | **الآن** | تحقّق من مصباح التدفئة (النظام لا يدفّئ) وأغلق تيارات الهواء |
| إجهاد حراري أو برد | قريبًا | المروحة تتفاعل بالفعل؛ تحقّق من المشارب ومن مصباح التدفئة |
| صندوق المزرعة صامت / منظّم الحرارة الاحتياطي يتحكم | قريبًا | المتحكم يشغّل المروحة وحده؛ تحقّق من تغذية صندوق المزرعة ومن سلكه |
| كتكوت يتصرف بشكل مختلف | عندما تستطيع | شاهد المقطع ثم الكتكوت؛ اعزله واتصل بالطبيب البيطري إن بدا مريضًا |
| بطارية ضعيفة / انقطاع الكهرباء | اليوم | تحقّق من الشاحن ومن الكهرباء |
| الرسائل النصية غير متاحة | اليوم | تحقّق من هاتف البوابة: مشغّل، متصل بشبكة المزرعة، وفيه رصيد |

### التحكم اليدوي

**التحكم ← ضبط السرعة يدويًا** يطلب منك التأكيد، ثم يعرض السرعة المطلوبة والسرعة المطبّقة. للسلامة، **لا تنزل المروحة أبدًا تحت حدّ التهوية الأدنى**، وإذا كان الهواء أبرد مما تحتاجه الكتاكيت تبقى على الحد الأدنى حتى في الوضع اليدوي. عند الانتهاء: **العودة إلى التلقائي**.
إذا لم يكن في هاتفك اتصال، تُعطَّل الأوامر (يظهر شريط يخبرك بذلك)، ولا يُحفظ أي أمر ليحرّك المروحة لاحقًا.

### إذا انقطع الإنترنت أو توقّف صندوق المزرعة

المتحكم الموجود في الحظيرة يواصل تشغيل المروحة وحده بمنظّم حرارة بسيط، ويرسل الرسائل النصية مباشرة عبر هاتف البوابة. أبقِ هاتف البوابة مشحونًا، متصلًا بشبكة المزرعة، وفيه رصيد.

### جرّب التطبيق دون مزرعة

في شاشة تسجيل الدخول اضغط **جرّب المزرعة التجريبية**: يوم محاكى، كل ثانية فيه تساوي دقيقتين، مع عطل في المروحة وتنبيه وتنبيه من الكاميرا. لا بيانات حقيقية.

</div>
