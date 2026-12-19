---
title: Zanussi Lite — الدليل الشامل للمناقشة والتشغيل
date: 2026-12-19
tags:
  - university/database
  - project/zanussi-lite
  - defense-guide
  - sql/mariadb
  - backend/flask
aliases:
  - Zanussi Lite Defense Guide
  - دليل مناقشة مشروع زانوسي لايت
status: ready
---

# Zanussi Lite — الدليل الشامل للمناقشة والتشغيل

> [!abstract] ملخص تنفيذي
> هذا الدليل مرجع كامل لمناقشة مشروع **Zanussi Lite** (`project-20261217-lite`): نظام متجر إلكتروني لمعالجة طلبات أجهزة **Zanussi** المنزلية، مبني على **8 جداول مُطبَّعة حتى مستوى 3NF / BCNF** باستخدام **MariaDB / MySQL (InnoDB)** مع واجهة **Python Flask + PyMySQL** (SQL خام بدون ORM). يغطي المشروع كافة متطلبات العميل (`C1`–`C5`) والأدمن (`A1`–`A5`) ومتطلبات قاعدة البيانات (`D1`–`D3`)، مع حماية مزدوجة عبر قيود `CHECK` و**8 Triggers** و**ACID Transactions**.

## فهرس المحتويات

- [[#1. نظرة عامة على المشروع والـ Architecture]]
- [[#2. تصميم قاعدة البيانات والـ ERD والـ Normalization (D1)]]
- [[#3. قيود سلامة البيانات (CHECK Constraints) والـ Triggers الـ 8 (D2)]]
- [[#4. الـ ACID Transactions والـ Concurrency Control (D3)]]
- [[#5. شرح تفصيلي للباك إند (website/app.py) والواجهات والتقارير (A5) والأمان]]
- [[#6. البيانات التجريبية (database_DML.sql)]]
- [[#7. بنك أسئلة المناقشة الشفوي]]
- [[#8. دليل التشغيل الكامل وتفاصيله]]

---

## 1. نظرة عامة على المشروع والـ Architecture

الهدف من المشروع هو بناء **E-Commerce Order Processing System** متكامل، مدمج وسهل العرض، يُطبّق مفاهيم هندسة قواعد البيانات بشكل عملي وحقيقي داخل المحرك (`InnoDB`) وليس فقط داخل كود الباك إند.

> [!info] لماذا تم استخدام Raw SQL مع PyMySQL بدلاً من ORM؟
> اختيار **PyMySQL** مباشرة بدون ORM (مثل SQLAlchemy) يهدف إلى ==التحكم الكامل والشفاف في استعلامات SQL، أقفال الصفوف `SELECT ... FOR UPDATE`، حدود المعاملات `conn.begin()` / `commit()` / `rollback()`، والتعامل المباشر مع أخطاء الـ Triggers وقيود `CHECK`== — وهو ما يُسهّل شرح كل تفصيلة تقنية في مناقشة الـ Database.

### خريطة تغطية المتطلبات (`C1`–`C5` / `A1`–`A5` / `D1`–`D3`)

| الكود | المتطلب | التنفيذ الفعلي في المشروع |
| :--- | :--- | :--- |
| `C1` | إدارة حساب العميل (تسجيل، دخول، خروج، تعديل ملف شخصي) | Routes: `/signup`, `/login`, `/logout`, `/profile` + تشفير `pbkdf2:sha256` |
| `C2` | كتالوج المنتجات والبحث والفلترة | Routes: `/` و `/products` (بحث نصي + فئة + توفر) و `/products/<pid>` |
| `C3` | سلة التسوق مع التحقق من المخزون | جدول `cart_items` + Routes: `/cart`, `/cart/add`, `/cart/update` + Triggers السلة |
| `C4` | إتمام الطلب والدفع والكوبونات | Route: `/checkout` (طرق الدفع الـ 4 + `eval_promo` + زر `apply_promo` و `place`) |
| `C5` | استعراض الطلبات السابقة وتفاصيلها | Route: `/orders` مع تجميع العناصر بدون N+1 Query |
| `A1` | إدارة المنتجات (إضافة/تعديل/تفعيل وإلغاء تفعيل) | Route: `/admin/products` |
| `A2` | متابعة المخزون والتنبيه بالمنتجات المنخفضة وإعادة الطلب | Routes: `/admin/stock` (ترتيب `stock <= reorder_level`) و `/admin/stock/reorder` |
| `A3` | إدارة طلبات الموردين وتأكيد الاستلام | Routes: `/admin/supplier-orders` و `/admin/supplier-orders/<soid>/confirm` + `trg_supplier_receive` |
| `A4` | إدارة أكواد الخصم (إنشاء وتفعيل/تعطيل) | Routes: `/admin/promos` و `/admin/promos/<pid>/toggle` |
| `A5` | التقارير التحليلية الـ 5 | Route: `/admin/reports` (المبيعات والشهرية، أفضل العملاء، الأكثر مبيعًا، طلبات الموردين المعلقة، استخدام الكوبونات) |
| `D1` | مخطط علاقات مُطبّع حتى `3NF / BCNF` | 8 جداول في `database_DDL.sql` + إثبات التدرج في `report.pdf` |
| `D2` | قيود `CHECK` و `FK` و `Triggers` لسلامة البيانات | `CHECK` + `ON DELETE RESTRICT/CASCADE` + 8 Triggers بـ `SIGNAL SQLSTATE '45000'` |
| `D3` | معاملات `ACID` ومنع التعارض (Race Conditions) | `autocommit=False` + `transaction()` في `website/db.py` + `SELECT ... FOR UPDATE` في `/checkout` |

### هيكل ملفات المشروع

```text
project-20261217-lite/
├── database_DDL.sql               # إنشاء قاعدة zanussi_lite + 8 جداول + CHECK + 8 Triggers
├── database_DML.sql               # بيانات تجريبية (مستخدمون، موردون، 8 منتجات، كوبونات، طلبات)
├── README.md                      # ملخص سريع للتشغيل والحسابات التجريبية
├── report.pdf                     # تقرير التصميم (ERD، إثبات التطبيع، لقطات الواجهة)
└── website/
    ├── app.py                     # تطبيق Flask الرئيسي (كل الـ Routes و Decorators و SQL Queries)
    ├── db.py                      # الاتصال بقاعدة البيانات، transaction()، وتحويل أخطاء MySQL
    ├── requirements.txt           # Flask, PyMySQL, python-dotenv, Werkzeug, cryptography
    ├── .env.example               # قالب متغيرات البيئة (الاتصال بقاعدة البيانات والمنفذ)
    ├── static/
    │   └── style.css              # تنسيقات الواجهة
    └── templates/                 # 14 قالب Jinja2 (base + صفحات العميل + صفحات الأدمن)
        ├── base.html
        ├── catalog.html
        ├── product.html
        ├── signup.html
        ├── login.html
        ├── profile.html
        ├── cart.html
        ├── checkout.html
        ├── orders.html
        ├── admin_products.html
        ├── admin_stock.html
        ├── admin_supplier_orders.html
        ├── admin_promos.html
        └── admin_reports.html
```

---

## 2. تصميم قاعدة البيانات والـ ERD والـ Normalization (D1)

قاعدة البيانات `zanussi_lite` تستخدم المحرك **`InnoDB`** لدعم الـ Foreign Keys والـ Row-Level Locking والمعاملات (`ACID`)، مع الترميز **`utf8mb4_unicode_ci`**.

### مخطط العلاقات (ERD)

```mermaid
erDiagram
    SUPPLIERS ||--o{ PRODUCTS : supplies
    SUPPLIERS ||--o{ SUPPLIER_ORDERS : fulfills
    PRODUCTS ||--o{ SUPPLIER_ORDERS : restocked_by
    USERS ||--o{ CART_ITEMS : owns
    PRODUCTS ||--o{ CART_ITEMS : added_to
    USERS ||--o{ ORDERS : places
    PROMO_CODES ||--o{ ORDERS : discounts
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_in

    USERS {
        int user_id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        varchar phone
        varchar address
        varchar role
        datetime created_at
    }

    SUPPLIERS {
        int supplier_id PK
        varchar name UK
        varchar phone
        varchar email UK
    }

    PRODUCTS {
        int product_id PK
        varchar name
        varchar category
        int supplier_id FK
        decimal price
        int stock
        int reorder_level
        text description
        tinyint is_active
    }

    SUPPLIER_ORDERS {
        int supplier_order_id PK
        int supplier_id FK
        int product_id FK
        int quantity
        varchar status
        datetime ordered_at
        datetime received_at
    }

    PROMO_CODES {
        int promo_id PK
        varchar code UK
        varchar discount_type
        decimal discount_value
        decimal min_order
        int max_uses
        datetime expires_at
        tinyint is_active
    }

    CART_ITEMS {
        int user_id PK, FK
        int product_id PK, FK
        int quantity
    }

    ORDERS {
        int order_id PK
        int user_id FK
        int promo_id FK "NULL"
        varchar shipping_address
        varchar payment_method
        decimal discount_amount
        varchar status
        datetime created_at
    }

    ORDER_ITEMS {
        int order_id PK, FK
        int product_id PK, FK
        int quantity
        decimal unit_price
    }
```

### تفاصيل الجداول الـ 8 وسياسات الـ Foreign Keys

| الجدول | المفتاح الأساسي (PK) | المفاتيح الفريدة (UK) والأجنبية (FK) | سياسة `ON DELETE` / `ON UPDATE` | ملاحظات التصميم |
| :--- | :--- | :--- | :--- | :--- |
| `users` | `user_id` | UK: `email` | — | يخزن العملاء والأدمن مع `role` (`customer`/`admin`) و `password_hash` |
| `suppliers` | `supplier_id` | UK: `name`, `email` | — | فصل بيانات الموردين لمنع الاعتماد المتعدي داخل `products` |
| `products` | `product_id` | FK: `supplier_id → suppliers` | `ON UPDATE CASCADE`, `ON DELETE RESTRICT` | يحتوي `stock`, `reorder_level`, و `is_active` (Soft Delete) |
| `supplier_orders` | `supplier_order_id` | FK: `supplier_id → suppliers`<br>FK: `product_id → products` | `ON UPDATE CASCADE`, `ON DELETE RESTRICT` | يتابع طلبات التوريد من `pending` إلى `received` مع `received_at` |
| `promo_codes` | `promo_id` | UK: `code` | — | `max_uses` قابل لأن يكون `NULL` (استخدام غير محدود) |
| `cart_items` | `(user_id, product_id)` | FK: `user_id → users`<br>FK: `product_id → products` | `ON DELETE CASCADE` لكليهما | جدول ربط `M:N` مؤقت بين المستخدم والمنتجات في السلة |
| `orders` | `order_id` | FK: `user_id → users`<br>FK: `promo_id → promo_codes` (NULL) | `ON UPDATE CASCADE`, `ON DELETE RESTRICT` | لا يخزن `order_total` — يُحسب ديناميكيًا؛ ويخزن `discount_amount` و `shipping_address` كلقطة تاريخية |
| `order_items` | `(order_id, product_id)` | FK: `order_id → orders`<br>FK: `product_id → products` | `order_id`: `CASCADE`<br>`product_id`: `RESTRICT` | يخزن `unit_price` التاريخي وقت الشراء لحماية الفواتير القديمة |

> [!tip] منطق اختيار `RESTRICT` مقابل `CASCADE`
> - نستخدم **`ON DELETE RESTRICT`** مع الكيانات التي لها **سجلات تاريخية مالية أو تشغيلية** (`users` في `orders`، `suppliers` في `products` و `supplier_orders`، `products` في `order_items` و `supplier_orders`، `promo_codes` في `orders`). بهذا لا يمكن حذف مورد أو منتج أو عميل مرتبط بفواتير سابقة عن طريق الخطأ (وبالنسبة للمنتجات نستخدم `is_active = 0` بدلاً من الحذف).
> - نستخدم **`ON DELETE CASCADE`** مع **الصفوف التابعة بالكامل لأبيها** والتي لا معنى لها بدونه (`cart_items` عند حذف المستخدم أو المنتج، و `order_items` عند حذف `orders`).

### إثبات التطبيع (Normalization Proof: `UNF -> 1NF -> 2NF -> 3NF / BCNF`)

1. **من `UNF` إلى `1NF` (إزالة المجموعات المتكررة):**
   - في الشكل غير المطبّع، قد يحتوي الطلب أو السلة على قائمة متكررة من المنتجات والكميات في صف واحد.
   - الحل: جعل كل عمود بقيمة ذرية (Atomic Scalar)، وفصل العناصر المتكررة في جدولين مستقلين: `cart_items(user_id, product_id)` و `order_items(order_id, product_id)`.
2. **من `1NF` إلى `2NF` (إزالة الاعتماد الجزئي — Partial Dependency):**
   - الجداول ذات المفتاح المركب هي `cart_items` و `order_items`.
   - كل عمود غير مفتاحي فيهما يعتمد على **المفتاح المركب بالكامل**:
     - في `cart_items`: `(user_id, product_id) -> quantity`.
     - في `order_items`: `(order_id, product_id) -> quantity, unit_price`.
   - اسم المنتج وفئته وسعره الحالي موجودة في `products` وليست مكررة في `order_items` (لو خزنا `product_name` في `order_items` لاعتمد على `product_id` فقط، وهو كسر لـ `2NF`).
3. **من `2NF` إلى `3NF / BCNF` (إزالة الاعتماد المتعدي — Transitive Dependency):**
   - تم فصل بيانات التواصل مع المورد (`name`, `phone`, `email`) في جدول `suppliers(supplier_id)` بدلاً من تكرارها في `products` (لمنع `product_id -> supplier_id -> supplier_phone`).
   - تم فصل قواعد وشروط الكوبون في جدول `promo_codes(promo_id)` بدلاً من تكرارها داخل `orders`.
   - لم يُخزَّن عمود مشتق مثل `order_total` داخل `orders`؛ بل يُحسب ديناميكيًا عبر `SUM(quantity * unit_price)` لمنع عدم الاتساق (Update Anomaly).
   - في كل جدول، كل محدد (Determinant) هو مفتاح مرشح (Candidate Key) — مما يحقق **BCNF**.

> [!important] الفرق بين Historical Snapshots والقيم المكررة ضد التطبيع
> قد يسألك الممتحن: لماذا تم تخزين `unit_price` في `order_items` و `shipping_address` و `discount_amount` في `orders`؟
> الإجابة: هذه ==**Historical Snapshots** وليست تكرارًا خاطئًا==. لو تغيّر سعر المنتج في `products` بعد شهر، أو عدّل العميل عنوانه في `users`، أو تغيّرت قيمة الخصم في `promo_codes`، فإن الفواتير السابقة يجب أن تظل مطابقة تمامًا لما حدث لحظة الشراء. أما إجمالي الفاتورة (`order_total`) فقابل للحساب المباشر من هذه اللقطات التاريخية، لذا لم نخزّنه.

---

## 3. قيود سلامة البيانات (`CHECK` Constraints) والـ Triggers الـ 8 (D2)

يعتمد النظام مبدأ **الدفاع المتعدد الطبقات (Defense in Depth)**: حتى لو حاول شخص التعديل في قاعدة البيانات مباشرة من الطرفية بدون المرور على Flask، فإن القيود والـ Triggers تمنع أي حالة غير صالحة.

### جدول قيود `CHECK` في `database_DDL.sql`

| الجدول | اسم القيد | التعبير المنطقي | الغرض |
| :--- | :--- | :--- | :--- |
| `users` | `chk_users_role` | `role IN ('customer', 'admin')` | حصر الأدوار المسموحة |
| `products` | `chk_prod_price` | `price > 0` | منع سعر صفر أو سالب |
| `products` | `chk_prod_stock` | `stock >= 0` | منع المخزون السالب |
| `products` | `chk_prod_reorder` | `reorder_level >= 0` | حد إعادة الطلب غير سالب |
| `products` | `chk_prod_active` | `is_active IN (0, 1)` | قيمة منطقية صريحة |
| `supplier_orders` | `chk_so_qty` | `quantity > 0` | كمية التوريد موجبة |
| `supplier_orders` | `chk_so_status` | `status IN ('pending', 'received')` | حالات طلب التوريد |
| `supplier_orders` | `chk_so_dates` | `(status = 'received' AND received_at IS NOT NULL) OR (status = 'pending' AND received_at IS NULL)` | تناسق الحالة مع تاريخ الاستلام |
| `promo_codes` | `chk_promo_type` | `discount_type IN ('percent', 'fixed')` | نوع الخصم |
| `promo_codes` | `chk_promo_val` | `discount_value > 0` | قيمة الخصم موجبة |
| `promo_codes` | `chk_promo_pct` | `discount_type <> 'percent' OR discount_value <= 100.00` | نسبة الخصم لا تتجاوز 100% |
| `promo_codes` | `chk_promo_min` | `min_order >= 0` | الحد الأدنى للطلب غير سالب |
| `promo_codes` | `chk_promo_uses` | `max_uses IS NULL OR max_uses > 0` | عدد الاستخدامات موجب أو غير محدود |
| `promo_codes` | `chk_promo_active` | `is_active IN (0, 1)` | قيمة منطقية صريحة |
| `cart_items` | `chk_cart_qty` | `quantity > 0` | كمية السلة موجبة |
| `orders` | `chk_ord_pay` | `payment_method IN ('Credit Card', 'Cash on Delivery', 'InstaPay', 'Vodafone Cash')` | طرق الدفع المعتمدة |
| `orders` | `chk_ord_disc` | `discount_amount >= 0` | الخصم غير سالب |
| `orders` | `chk_ord_status` | `status IN ('confirmed', 'shipped', 'delivered', 'cancelled')` | حالات الطلب |
| `order_items` | `chk_oi_qty` | `quantity > 0` | كمية الصنف في الطلب موجبة |
| `order_items` | `chk_oi_price` | `unit_price > 0` | سعر الوحدة موجب |

### الـ Triggers الـ 8 (كلها تستخدم `SIGNAL SQLSTATE '45000'`)

| المجموعة | اسم الـ Trigger | التوقيت والحدث | الجدول | الوظيفة ورسالة الخطأ |
| :--- | :--- | :--- | :--- | :--- |
| **السلة** | `trg_cart_ins` | `BEFORE INSERT` | `cart_items` | يمنع إضافة منتج غير نشط (`is_active = 0`) أو كمية `> stock` |
| **السلة** | `trg_cart_upd` | `BEFORE UPDATE` | `cart_items` | نفس التحقق عند تعديل الكمية في السلة |
| **الطلبات والكوبونات** | `trg_order_promo` | `BEFORE INSERT` | `orders` | يمنع `discount_amount > 0` بدون `promo_id`؛ ويتحقق من `is_active` و `expires_at` مقارنةً بـ `COALESCE(NEW.created_at, CURRENT_TIMESTAMP)`، ويتحقق من `max_uses` مع استبعاد الطلبات الملغاة (`status <> 'cancelled'`) |
| **الطلبات والكوبونات** | `trg_order_item_chk` | `BEFORE INSERT` | `order_items` | يتحقق أن `products.stock >= NEW.quantity` قبل تسجيل الصنف |
| **الطلبات والكوبونات** | `trg_order_item_deduct` | `AFTER INSERT` | `order_items` | يخصم الكمية تلقائيًا: `stock = stock - NEW.quantity` |
| **الموردين** | `trg_supplier_chk` | `BEFORE INSERT` | `supplier_orders` | يتأكد أن المنتج المطلوب يتبع نفس المورد المحدد (`v_sup <> NEW.supplier_id`) |
| **الموردين** | `trg_supplier_before_upd` | `BEFORE UPDATE` | `supplier_orders` | يمنع تعديل طلب تم استلامه بالفعل (`OLD.status = 'received'`)، ويملأ `received_at = CURRENT_TIMESTAMP` تلقائيًا إذا تحول إلى `received` وكان التاريخ `NULL` |
| **الموردين** | `trg_supplier_receive` | `AFTER UPDATE` | `supplier_orders` | عند انتقال الحالة من `pending` إلى `received` يضيف الكمية تلقائيًا إلى `products.stock` |

> [!example] كيف تصل رسائل الـ Triggers للمستخدم في الواجهة؟
> في ملف `website/db.py` توجد الدالة `db_error_msg(exc)`:
> - كود **`1644`** (أخطاء `SIGNAL SQLSTATE '45000'` من الـ Triggers): يُرجع نص الرسالة الأصلي (`MESSAGE_TEXT`) كما هو لعرضه في Flash Banner.
> - كود **`3819` / `4025`** (مخالفة قيود `CHECK` في MySQL / MariaDB): يُرجع `Validation error: ...`.
> - كود **`1062`** (تكرار `UNIQUE` مثل البريد الإلكتروني أو كود الخصم): يُرجع `"Duplicate entry: email or promo code already exists."`.

---

## 4. الـ ACID Transactions والـ Concurrency Control (D3)

### إدارة الاتصال والمعاملات في `website/db.py`

- **`get_db()`**: يفتح اتصال `PyMySQL` واحد لكل Request ويخزنه في كائن Flask `g`، مع **`DictCursor`** و **`autocommit=False`**.
- **`close_db()`**: مُسجَّل عبر `app.teardown_appcontext(close_db)` لضمان إغلاق الاتصال تلقائيًا بعد كل Request.
- **`transaction()`**: Context Manager صريح ينفذ:
  1. `conn.begin()` لبدء المعاملة.
  2. يمرر الـ `cur` إلى الكود داخل `with transaction() as cur:`.
  3. إذا اكتملت كل العمليات بنجاح ينفذ `conn.commit()`.
  4. إذا حدث أي استثناء (Trigger error, `CHECK` error, `ValueError`) ينفذ **`conn.rollback()`** ويعيد رمي الاستثناء ليلتقطه الـ Route.

```python
@contextmanager
def transaction():
    """Explicit ACID transaction block with automatic commit/rollback."""
    conn = get_db()
    conn.begin()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
```

### تسلسل عملية `POST /checkout` (مع `SELECT ... FOR UPDATE`)

```mermaid
sequenceDiagram
    actor C as Customer
    participant F as Flask (/checkout)
    participant DB as MariaDB / InnoDB
    participant T as DB Triggers

    C->>F: POST /checkout (action=place, promo_code, addr, pm)
    F->>DB: conn.begin()
    F->>DB: SELECT cart_items JOIN products ... FOR UPDATE
    Note over DB: Row-level lock on user cart & product rows
    DB-->>F: locked rows (or empty -> rollback)
    F->>DB: eval_promo(): SELECT * FROM promo_codes WHERE UPPER(code)=%s FOR UPDATE
    Note over DB: Row-level lock on promo row
    alt Promo invalid / expired / limit reached
        F->>DB: conn.rollback()
        F-->>C: Flash error message
    else Promo valid (or empty)
        F->>DB: INSERT INTO orders (...)
        DB->>T: trg_order_promo (BEFORE INSERT)
        T-->>DB: OK (or SIGNAL 45000 -> rollback)
        loop Each item in locked cart
            F->>DB: INSERT INTO order_items (...)
            DB->>T: trg_order_item_chk (BEFORE INSERT)
            DB->>T: trg_order_item_deduct (AFTER INSERT -> stock - qty)
        end
        F->>DB: DELETE FROM cart_items WHERE user_id=%s
        F->>DB: conn.commit()
        F-->>C: Redirect /orders ("Order #oid confirmed!")
    end
```

### تطبيق خصائص ACID الأربع في المشروع

| الخاصية | كيف تحققت فعليًا في Zanussi Lite؟ |
| :--- | :--- |
| **Atomicity (الذرية)** | عملية إنشاء الطلب (`INSERT orders` + `INSERT order_items` + خصم المخزون بالـ Trigger + `DELETE cart_items`) تتم داخل `with transaction() as cur:` واحد. لو فشل العنصر الثالث بسبب نفاد المخزون، يُلغى الطلب والعناصر الأولى ولا تُفرَّغ السلة. |
| **Consistency (الاتساق)** | عبر قيود `CHECK` و `FK` (`RESTRICT`/`CASCADE`) والـ 8 Triggers — لا يمكن الوصول لحالة غير متسقة (مثل مخزون سالب أو خصم بدون كوبون أو طلب توريد مستلم بدون `received_at`). |
| **Isolation (العزل)** | عبر **`SELECT ... FOR UPDATE`** على `cart_items`/`products` وعلى صف `promo_codes` في `/checkout`، وعلى `cart_items` في `/cart/add`، وعلى `products` في `/admin/stock/reorder`. لو عميلان طلبا آخر قطعة في نفس اللحظة، ينتظر الثاني انتهاء الأول ثم يرى المخزون الفعلي المحدّث فيُمنع الـ **Overselling / Race Condition**. |
| **Durability (الديمومة)** | محرك `InnoDB` يضمن بقاء البيانات بعد `conn.commit()` حتى في حالة إعادة تشغيل الخادم. |

> [!warning] ملاحظة دقيقة حول `eval_promo` في وضع المعاينة
> عند ضغط العميل على زر `apply_promo` في `/checkout`، تُستدعى `eval_promo()` فقط لحساب وعرض الخصم قبل التأكيد؛ بينما عند الضغط على `place` تُعاد قراءة السلة وتُعاد تصفية الكوبون **داخل المعاملة الذرية مع `FOR UPDATE`** — لذلك حتى لو انتهى الكوبون أو استُهلك آخر استخدام له بين المعاينة والتأكيد، فلن يمر الطلب!

---

## 5. شرح تفصيلي للباك إند (`website/app.py`) والواجهات والتقارير (A5) والأمان

### الـ Decorators والـ Context Processor

- **`@login_required`**: يوجّه غير المسجلين إلى `/login`.
- **`@customer_required`**: يمنع غير المسجلين، وإذا كان المستخدم `admin` يوجّهه إلى `/admin/products` لأن السلة والشراء لحسابات العملاء فقط.
- **`@admin_required`**: يتحقق أن `session.get("role") == "admin"`، وإلا يعيد التوجيه لصفحة الدخول.
- **`inject_counts()`**: `@app.context_processor` يحسب `nav_cart_qty` (`COALESCE(SUM(quantity), 0)`) لعرض عداد السلة في شريط التنقل (`base.html`) للعملاء فقط.

### مسارات العميل (`C1`–`C5`)

| المسار | الطريقة | الوظيفة وتفاصيل التنفيذ |
| :--- | :--- | :--- |
| `/` و `/products` | `GET` | كتالوج المنتجات مع بحث نصي (`q` على `name` و `description`)، فلتر `category`، وفلتر `availability=in_stock`. يبني شروط `WHERE` ديناميكيًا مع Parameterized `%s`. يخفي المنتجات غير النشطة (`is_active = 1`) عن غير الأدمن. |
| `/products/<int:pid>` | `GET` | تفاصيل المنتج مع اسم المورد؛ يُرجع `404` إذا كان غير موجود أو غير نشط لغير الأدمن. |
| `/signup` | `GET`, `POST` | تسجيل عميل جديد (`role='customer'` ثابتًا)، تشفير كلمة المرور بـ `pbkdf2:sha256`، حفظ الجلسة مباشرة. |
| `/login` | `GET`, `POST` | التحقق عبر `check_password_hash`، استدعاء `session.clear()` لمنع Session Fixation، توجيه الأدمن لـ `/admin/products` والعميل لـ `/catalog`. |
| `/logout` | `POST` | مسح الجلسة بالكامل (`session.clear()`). |
| `/profile` | `GET`, `POST` | تعديل الاسم، الإيميل، الهاتف، العنوان، واختياريًا كلمة المرور الجديدة (تُحدَّث فقط إذا أُرسلت). |
| `/cart` | `GET` | عرض السلة مع حساب `line_total` في SQL والإجمالي في Python باستخدام `Decimal` (لتجنب أخطاء الفاصلة العائمة `float`). |
| `/cart/add` | `POST` | يتحقق من وجود الصنف بـ `FOR UPDATE` ثم `UPDATE` (بجمع الكمية) أو `INSERT`؛ الـ Trigger يمنع تجاوز المخزون أو المنتجات غير النشطة. |
| `/cart/update` | `POST` | إذا كانت الكمية `<= 0` يحذف الصنف، وإلا يحدّثه (وتُطبّق `trg_cart_upd`). |
| `/checkout` | `GET`, `POST` | خطوتان: `action=apply_promo` (معاينة الخصم) و `action=place` (معاملة `ACID` كاملة). طرق الدفع: `Credit Card`, `Cash on Delivery`, `InstaPay`, `Vodafone Cash`. |
| `/orders` | `GET` | يعرض الطلبات السابقة بترتيب تنازلي (`ORDER BY o.order_id DESC`) مع `GREATEST(SUM(oi.quantity*oi.unit_price)-o.discount_amount, 0) AS final_total`. ==لتجنب مشكلة N+1 Queries== يجلب كل `order_items` باستعلام واحد باستخدام `WHERE oi.order_id IN (...)` ويجمعها في `items_map`. |

### مسارات الأدمن (`A1`–`A4`)

- **`/admin/products` (`GET`, `POST`)**: إدارة المنتجات (إضافة منتج جديد أو تعديل منتج موجود عبر `?edit=<id>`). يتيح تعديل السعر والمخزون و `reorder_level` وحالة التفعيل `is_active`.
- **`/admin/stock` (`GET`)**: يعرض كل المنتجات مع `pending_qty` (مجموع الطلبات `pending` للمنتج عبر Correlated Subquery)، ويرتب المنتجات التي وصلت أو هبطت تحت حد إعادة الطلب في الأعلى: `ORDER BY (p.stock <= p.reorder_level) DESC, p.stock ASC`.
- **`/admin/stock/reorder` (`POST`)**: يقفل صف المنتج بـ `FOR UPDATE` لجلب `supplier_id` الصحيح ثم ينشئ صفًا في `supplier_orders`.
- **`/admin/supplier-orders` (`GET`)**: يعرض جميع طلبات الموردين مع ترتيب الـ `pending` أولاً.
- **`/admin/supplier-orders/<int:soid>/confirm` (`POST`)**: يحدّث الحالة فقط (`SET status='received', received_at=NOW()`)؛ ولا يعدّل `products.stock` من Python إطلاقًا — ==زيادة المخزون مسؤولية `trg_supplier_receive` بالكامل==.
- **`/admin/promos` (`GET`, `POST`)** و **`/admin/promos/<int:pid>/toggle` (`POST`)**: إنشاء أكواد خصم جديدة مع عرض عدد مرات الاستخدام (`times_used`) وإجمالي ما وفّره كل كود (`total_saved`) باستخدام `LEFT JOIN`، مع زر تبديل الحالة عبر `is_active = 1 - is_active`.

#### مسار إعادة التوريد واستلام البضاعة

```mermaid
flowchart LR
    A["/admin/stock\n(stock <= reorder_level)"] --> B["POST /admin/stock/reorder\nINSERT supplier_orders (pending)"]
    B --> C["trg_supplier_chk\n(تأكيد تطابق المنتج مع المورد)"]
    C --> D["POST /admin/supplier-orders/id/confirm\nUPDATE status = 'received'"]
    D --> E["trg_supplier_before_upd\n(منع إعادة التأكيد + ضبط received_at)"]
    E --> F["trg_supplier_receive\n(products.stock += quantity)"]
```

### التقارير التحليلية الـ 5 في `/admin/reports` (`A5`)

1. **ملخص المبيعات والإيرادات الشهرية (Sales Summary & Monthly Breakdown)**:
   - يحسب إجمالي الطلبات، `gross_sales`، `total_discounts`، و `net_revenue = gross_sales - total_discounts` (مع استبعاد `status = 'cancelled'`).
   - التوزيع الشهري باستخدام `DATE_FORMAT(o.created_at, '%Y-%m')`.
2. **أفضل العملاء (Top Customers)**:
   - يرتب العملاء تنازليًا حسب صافي الإنفاق (`net_spent`) مع عدد الطلبات.
3. **المنتجات الأكثر مبيعًا (Best Sellers)**:
   - يرتب المنتجات حسب `units_sold DESC, revenue DESC`.
4. **طلبات الموردين المعلقة (Pending Supplier Orders)**:
   - يعرض الطلبات التي حالتها `pending` مرتبة من الأقدم للأحدث (`ORDER BY so.ordered_at ASC`).
5. **استخدام أكواد الخصم (Promo Usage)**:
   - يستخدم **`LEFT JOIN`** بين `promo_codes` و `orders` مع شرط `o.status <> 'cancelled'` **في جملة `ON`** وليس في `WHERE` — حتى تظهر الكوبونات التي لم تُستخدم بعد بعدد `0` بدلاً من اختفائها.

> [!warning] حيلة تقنية مهمة في المناقشة: تجنب خطأ الـ Fan-out / Multiplication Bug
> في تقرير **Sales Summary** وتقرير **Top Customers**، نعمل `JOIN` بين `orders` و `order_items`. لو كان هناك طلب واحد فيه **3 منتجات**، فإن هذا الطلب يتكرر في **3 صفوف** بعد الـ `JOIN`.
> لو كتبنا `SUM(o.discount_amount)` مباشرةً في الاستعلام الرئيسي، ==فإن خصم الطلب سيُحسب 3 مرات بالخطأ==!
> الحل المستخدم في [app.py](file:///mnt/Data/tahak/ANU/7th%20term/DataBase/lab/DB-project_lab/project-20261217-lite/website/app.py#L460-L483) هو حساب `discount_amount` عبر **Subquery منفصل على جدول `orders` وحده** قبل الربط مع `order_items` (وكذلك استخدام `COUNT(DISTINCT o.order_id)` بدلاً من `COUNT(*)`).

### ملخص الأمان (Security)

- **منع SQL Injection**: كل مدخلات المستخدم تمر عبر Parameterized Queries (`%s`) في PyMySQL. (الجزء الوحيد المبني ديناميكيًا في `catalog()` هو أسماء شروط ثابتة مكتوبة بالكود بينما القيم نفسها تمرر كـ `%s` في `tuple(params)`.)
- **حماية كلمات المرور**: تخزين Hash فقط باستخدام `werkzeug.security.generate_password_hash(..., method="pbkdf2:sha256")` والتحقق بـ `check_password_hash`.
- **صلاحيات الوصول (RBAC)**: فصل كامل بين حساب العميل وحساب الأدمن عبر Decorators، مع تصفية الجلسة بـ `session.clear()` عند الدخول والخروج.
- **دقة الحسابات المالية**: استخدام `Decimal` في Python و `DECIMAL(10, 2)` في SQL بدلاً من `float`.

---

## 6. البيانات التجريبية (`database_DML.sql`)

تم تجهيز قاعدة البيانات ببيانات واقعية تختبر كل ميزات النظام والـ Triggers:

- **المستخدمون (4 حسابات):**
  - الأدمن: `Ahmed Mansour` (`admin@zanussi.eg` / `Admin@123`).
  - العملاء: `Sara Hassan` (`sara@example.com`)، `Omar Khaled` (`omar@example.com`)، `Mona Ibrahim` (`mona@example.com`) — كلمة مرور العملاء `Customer@123`.
- **الموردون (3 موردين):**
  - `Zanussi 10th of Ramadan Factory` (ID: 1)
  - `Zanussi Cooling Systems Co.` (ID: 2)
  - `Delta Built-In Cooking Supply` (ID: 3)
- **المنتجات (8 أجهزة Zanussi):**
  - تشمل غسالات، ثلاجة وفريزر، بوتاجاز وفرن مدمج، تكييف، وسخان مياه.
  - المنتجات التي وصلت لـ `reorder_level` أو أقل (بعد خصم الطلبات التجريبية الـ 5 وزيادة طلب التوريد #1):
    - `Zanussi FrostFree 230L Vertical Freezer` (ID: 4): يبدأ بـ `1` ويُباع `1` في Order #4 -> **0 (Out of Stock)**.
    - `Zanussi Lindo 7kg Front-Load Washer` (ID: 2): يبدأ بـ `4` ويُباع `2` -> **2 (Low Stock <= 4)**.
    - `Zanussi Built-In Electric Fan Oven 72L` (ID: 6): يبدأ بـ `3` ويُباع `1` -> **2 (Low Stock <= 3)**.
- **طلبات الموردين (3 طلبات):**
  - Order #1 (ID: 1، منتج 1، كمية 3): يُدرج `pending` ثم يُحدّث إلى `received` داخل الـ DML نفسه — **ما يُطلق فعليًا `trg_supplier_receive` (+3 للمخزون)** لتصل الكمية إلى 10 قبل مبيعات الطلبات الـ 5، ثم يُباع منه 2 فتتبقى `8`.
  - Order #2 (منتج 4، كمية 6) و Order #3 (منتج 2، كمية 8): ما زالا `pending` وجاهزين لتجربة زر `Confirm` أثناء العرض.
- **أكواد الخصم (3 كوبونات):**
  - `ZANUSSI10`: خصم نسبة `10%`، حد أدنى `3000 EGP`، حد أقصى `50` استخدام، ينتهي `2027-12-31`.
  - `SAVE500`: خصم ثابت `500 EGP`، حد أدنى `5000 EGP`، حد أقصى `30` استخدام، ينتهي `2027-12-31`.
  - `OLD2025`: خصم ثابت `1500 EGP`، حد أدنى `2000 EGP`، ينتهي **`2025-03-31`** (لاختبار رفض الـ Trigger أثناء العرض).
- **الطلبات التاريخية (5 طلبات):**
  - منها Order #1 بتاريخ `2025-02-14` يستخدم `OLD2025` (مسموح لأن وقت الطلب كان قبل انتهاء الكوبون في `2025-03-31`).
  - الطلبات #2–#5 موزعة على `InstaPay` و `Cash on Delivery` و `Credit Card` و `Vodafone Cash` لإثبات جميع طرق الدفع والتقارير.
- **سلة التسوق الجاهزة (لـ Sara):**
  - تحتوي عنصرين جاهزين لتجربة الـ Checkout مباشرة: منتج #1 (كمية 1) ومنتج #8 (كمية 1).

---

## 7. بنك أسئلة المناقشة الشفوي

> [!question]- 1. ليه خزّنت `unit_price` في `order_items` و `shipping_address` في `orders`؟ مش ده ضد الـ Normalization؟
> لا، هذه **Historical Snapshots**. السعر الحالي في `products` والعنوان في `users` قابلان للتغيير في أي وقت، بينما الفاتورة التاريخية يجب أن تحفظ السعر والعنوان الفعليين لحظة إتمام الطلب. القيمة المشتقة الوحيدة (`order_total`) هي التي لم تُخزَّن وتُحسب ديناميكيًا.

> [!question]- 2. ليه حطيت التحقق في Triggers في قاعدة البيانات رغم وجوده في Python (`eval_promo`)؟
> هذا مبدأ **Defense in Depth**:
> - طبقة **Python** تعطي تجربة مستخدم أسرع ورسائل تحقق فورية (مثل زر `Apply Promo`).
> - طبقة **Database (Triggers & CHECK)** تحمي سلامة البيانات ضد أي وصول مباشر لقاعدة البيانات من SQL CLI أو تطبيق آخر، وتضمن أن القاعدة نفسها تفرض قواعد العمل.

> [!question]- 3. في `admin_reports`، ليه حسبت `total_discounts` و `discount_amount` باستخدام Subquery بدل `SUM(o.discount_amount)` مع الـ `JOIN`؟
> لتجنب **Fan-out / Multiplication Bug**. عند عمل `JOIN` بين `orders` و `order_items` يتكرر كل طلب بعدد منتجاته، فلو جمعنا `o.discount_amount` مباشرة سيتضاعف الخصم بعدد المنتجات. الـ Subquery تضمن جمع خصم كل طلب مرة واحدة فقط.

> [!question]- 4. إزاي Order #1 في `database_DML.sql` استخدم كوبون `OLD2025` وهو منتهي الصلاحية؟
> لأن Order #1 تاريخه `2025-02-14` أي قبل تاريخ انتهاء الكوبون (`2025-03-31`)، والـ Trigger `trg_order_promo` يقارن `COALESCE(NEW.created_at, CURRENT_TIMESTAMP) > v_exp`. لذلك يقبل تسجيل البيانات التاريخية الصحيحة، لكن عند محاولة استخدام `OLD2025` اليوم في الـ Checkout يُرفض فورًا.

> [!question]- 5. إيه دور `SELECT ... FOR UPDATE` في الـ Checkout؟
> يقوم بعمل **Row-Level Lock** على صفوف السلة والمنتجات وكوبون الخصم حتى تنتهي المعاملة (`commit` أو `rollback`). لو عميلين اشتريا آخر قطعة في المخزن أو آخر استخدام متاح لكوبون في نفس اللحظة، ينتظر الثاني انتهاء الأول ثم يرى الحالة الحقيقية المحدّثة فيُمنع الـ **Overselling / Race Condition**.

> [!question]- 6. إيه الفرق بين `ON DELETE RESTRICT` و `ON DELETE CASCADE`؟ وليش اخترت كل واحد في مكانه؟
> - **`RESTRICT`**: يمنع حذف الصف الأب إذا كان له سجلات مرتبطة — استخدمناه مع `users`, `suppliers`, `products`, `promo_codes` لحماية السجلات المالية والتاريخية.
> - **`CASCADE`**: يحذف الصفوف التابعة تلقائيًا عند حذف الأب — استخدمناه مع `cart_items` و `order_items.order_id` لأنها صفوف لا قيمة لها مستقلة.

> [!question]- 7. ليه لازم نستخدم محرك `InnoDB` ومش `MyISAM`؟
> لأن `MyISAM` لا يدعم الـ **Transactions (`COMMIT`/`ROLLBACK`)** ولا الـ **Foreign Keys** ولا الـ **Row-Level Locking** (`FOR UPDATE`) — وكلها أساسيات متطلبات `D2` و `D3` في هذا المشروع.

> [!question]- 8. إزاي التطبيق محمي من SQL Injection؟
> عبر استخدام **Parameterized Queries (`%s`)** في جميع استعلامات PyMySQL. حتى في الفلاتر الديناميكية داخل `catalog()`، لا يُدمج أي نص قادم من المستخدم مباشرة في جملة SQL، بل تُضاف فقط شروط ثابتة وتُمرر القيم في `tuple(params)`.

> [!question]- 9. في تقرير `promo_usage` ليه استخدمت `LEFT JOIN` وحطيت `o.status <> 'cancelled'` في `ON` مش في `WHERE`؟
> حتى تظهر جميع الأكواد بما فيها الأكواد التي لم تُستخدم أبدًا (أو التي استُخدمت في طلبات ملغاة فقط) بنتيجة `0` استخدامات. لو وضعنا شرط `o.status <> 'cancelled'` في `WHERE` لحوّلت النتيجة فعليًا إلى `INNER JOIN` واختفت الكوبونات غير المستخدمة.

> [!question]- 10. ليه ما خزّناش `order_total` كعمود في جدول `orders`؟
> لأن `order_total` قيمة مشتقة (Derived Attribute) من `SUM(order_items.quantity * order_items.unit_price) - orders.discount_amount`. تخزينها يُنتج تكرارًا غير ضروري (Redundancy) ويعرّض النظام لـ Update Anomaly إذا تغيّر أي عنصر في `order_items`.

---

## 8. دليل التشغيل الكامل وتفاصيله

### المتطلبات الأساسية (Prerequisites)

- **MariaDB 10.5+** أو **MySQL 8.0+** (يعمل محليًا على المنفذ `3306`).
- **Python 3** مع `venv`.
- الحزم الموجودة في `website/requirements.txt`:
  - `Flask>=3.0.0`
  - `PyMySQL>=1.1.0`
  - `python-dotenv>=1.0.0`
  - `Werkzeug>=3.0.0`
  - `cryptography>=42.0.0` (مطلوبة لاتصال PyMySQL مع أنظمة المصادقة الحديثة مثل `caching_sha2_password`).

### خطوات التشغيل خطوة بخطوة

#### الخطوة 1: إنشاء قاعدة البيانات وتحميل البيانات التجريبية

من داخل مجلد المشروع (`project-20261217-lite/`):

```bash
mariadb -h 127.0.0.1 -P 3306 -u root -p < database_DDL.sql
mariadb -h 127.0.0.1 -P 3306 -u root -p < database_DML.sql
```

*(إذا كنت تستخدم MySQL بدلاً من MariaDB استبدل `mariadb` بـ `mysql`.)*

> [!note] ملاحظة
> ملف `database_DDL.sql` يبدأ بـ `DROP DATABASE IF EXISTS zanussi_lite;`، لذا إعادة تشغيله مع `database_DML.sql` تعيد قاعدة البيانات لحالتها النظيفة تمامًا في أي وقت.

#### الخطوة 2: إنشاء البيئة الافتراضية وتثبيت الاعتماديات

```bash
cd website
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

#### الخطوة 3: إعداد ملف البيئة `.env`

إذا لم يكن `.env` موجودًا بعد، انسخه من القالب `.env.example`:

```bash
cp .env.example .env
```

محتوى المتغيرات ومعناها (من `website/.env.example`):

| المتغير | القيمة الافتراضية | الوصف |
| :--- | :--- | :--- |
| `SECRET_KEY` | `zanussi-lite-secret-key` | مفتاح توقيع جلسات Flask (Cookies) |
| `DB_HOST` | `127.0.0.1` | عنوان خادم قاعدة البيانات |
| `DB_PORT` | `3306` | منفذ خادم MariaDB / MySQL |
| `DB_USER` | `root` | اسم مستخدم قاعدة البيانات |
| `DB_PASSWORD` | *(فارغ)* | ==كلمة مرور قاعدة البيانات — ضعها بين علامتي تنصيص إذا كانت تحتوي على `#`== |
| `DB_NAME` | `zanussi_lite` | اسم قاعدة البيانات (يجب أن يطابق `database_DDL.sql`) |
| `PORT` | `5001` | المنفذ الذي يعمل عليه خادم Flask |

#### الخطوة 4: تشغيل خادم Flask

```bash
.venv/bin/python3 app.py
```

بعد ذلك افتح المتصفح على: **`http://127.0.0.1:5001`**

### الحسابات التجريبية وأكواد الخصم

| النوع | المعرّف / الكود | كلمة المرور / التفاصيل |
| :--- | :--- | :--- |
| **Admin** | `admin@zanussi.eg` | `Admin@123` |
| **Customer** | `sara@example.com` | `Customer@123` *(لديها سلة جاهزة فيها عنصران)* |
| **Customer** | `omar@example.com` | `Customer@123` |
| **Customer** | `mona@example.com` | `Customer@123` |
| **Promo (فعال)** | `ZANUSSI10` | خصم `10%` — حد أدنى `3000 EGP` |
| **Promo (فعال)** | `SAVE500` | خصم ثابت `500 EGP` — حد أدنى `5000 EGP` |
| **Promo (منتهي)** | `OLD2025` | ينتهي `2025-03-31` — ==لاختبار رفض الـ Trigger== |

### قائمة تحقق للعرض العملي (Live Demo Checklist)

- [ ] **التأكد من تشغيل الخدمة**: MariaDB يعمل والبيانات مُحمّلة نظيفة (`DDL` ثم `DML`).
- [ ] **رحلة العميل (`sara@example.com`)**:
  - [ ] افتح الكتالوج وجرّب البحث النصي والفلترة بالفئة و `In Stock`.
  - [ ] افتح السلة (مملوءة مسبقًا بعنصرين) وجرّب تعديل الكمية لأكثر من المخزون المتاح لإظهار رفض `trg_cart_upd`.
  - [ ] ادخل `/checkout` وجرّب الكوبون المنتهي `OLD2025` لإظهار رسالة الخطأ.
  - [ ] طبّق الكوبون الفعال `ZANUSSI10` ثم أكّد الطلب.
  - [ ] اعرض `/orders` لتوضيح تفاصيل الفاتورة والخصم، وتحقق من نقص المخزون في الكتالوج.
- [ ] **رحلة الأدمن (`admin@zanussi.eg`)**:
  - [ ] افتح `/admin/products` واعرض المنتجات وإمكانية التعديل أو تعطيل منتج (`is_active`).
  - [ ] افتح `/admin/stock` وأظهر المنتجات التي وصلت لـ `reorder_level`، ثم نفّذ **Reorder**.
  - [ ] افتح `/admin/supplier-orders` واضغط **Confirm** على طلب `pending` وأثبت أن المخزون زاد تلقائيًا بالـ Trigger `trg_supplier_receive`.
  - [ ] افتح `/admin/promos` واعرض إحصائيات الاستخدام وزر التفعيل/التعطيل.
  - [ ] افتح `/admin/reports` واستعرض التقارير الـ 5 (خاصةً المبيعات الشهرية، أفضل العملاء، واستخدام الكوبونات).

> [!warning] حلول سريعة لمشاكل محتملة يوم المناقشة (Troubleshooting)
> - **خطأ `Access denied` عند الاتصال بقاعدة البيانات**: تأكد من `DB_USER` و `DB_PASSWORD` في `website/.env`، ولو كلمة المرور فيها الرمز `#` ضعها بين علامتي تنصيص مزدوجة `"..."` حتى لا يعتبرها `python-dotenv` بداية تعليق.
> - **خطأ `Can't connect to MySQL server on 127.0.0.1:3306`**: تأكد أن خدمة MariaDB/MySQL تعمل (`sudo systemctl status mariadb` أو تشغيلها عبر `start`).
> - **خطأ `Address already in use` على المنفذ `5001`**: غيّر `PORT` في `.env` إلى `5002` أو أوقف العملية القديمة التي تشغل المنفذ `5001`.
> - **إعادة المشروع لحالته الأصلية بعد التجارب**: أعد تنفيذ أمري `database_DDL.sql` و `database_DML.sql` لإرجاع المخزون والطلبات والكوبونات لنقطة البداية.
