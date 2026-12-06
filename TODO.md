# TODO — EGGER Decor → Blender Material

> **Code convention:** all code, comments and docstrings are in **English**.
> Project documentation (`README.md`, `TODO.md`) is in Bulgarian for the user.

Blender add-on, който прави реалистичен материал за мебелни детайли (ПДЧ/МДФ декор, напр. EGGER)
от една единствена снимка на декора, с реален физически мащаб в метри.

**Целева версия:** Blender **5.x** (тествано на 5.2.3 LTS, Python 3.13 — headless). 4.x не се поддържа.
**Repo:** `https://github.com/bained/blender-decor-mat` (публично, GPL-3.0-or-later)
**Локална папка:** `F:\Desktop\tmp\programming\blender\decor_material`

---

## 0. Анализ на стария скрипт (`decor_material.py`) — защо гърми

| # | Проблем | Последица |
|---|---------|-----------|
| 1 | Анотации на оператора: `filepath: StringProperty(...)` вместо `filepath: bpy.props.StringProperty(...)` | `NameError` при импорт → add-on-ът не се инсталира/активира |
| 2 | `assign_to_active: bpy.types.BoolProperty(...)` — `bpy.types` няма `BoolProperty` | същата грешка при импорт |
| 3 | `bl_info["blender"] = (4, 0, 0)` — старият формат, който 5.x вече не разбира | добавя се в списъка, но legacy pipeline гърми |
| 4 | Няма пакетна структура (`__init__.py`) и няма archive структура за „Install from Disk“ | инсталацията е невалидна |
| 5 | `mat.use_nodes = True` (deprecated в 5.x) + `context.active_object.data` без проверка за `None` | warning-и и евентуален crash при не-меш обект |
| 6 | `mapping.inputs["Scale"]` = (1/w, 1/h) върху **Object** координати | работи само ако обектът е с мащаб 1; при UV координати е напълно грешно |
| 7 | Noise текстурата е вързана към **същия** Mapping (в метри) → `Noise.Scale = 25` значи шум на всеки 4 см | шумът е неконтролируем (или прекалено едър, или прекалено фин) |
| 8 | `Map Range` ползва `From Min/Max = 0.2/0.8` без `clamp` | при стойност извън диапазона → Roughness > 1 или < 0 |
| 9 | Roughness вариантът не е свързан с ориентацията на фладера (по дължината на дървесината) | изкуствен, „облачен“ отблясък |
| 10 | Няма UI за повторна настройка, няма запис на параметрите върху материала | след създаване материалът е „заключен“ |
| 11 | Няма тест, няма валидация, няма обработка на грешки при зареждане на изображение | трудно debuggable |

**Извод:** запазваме идеята и структурата (TexCoord → Mapping → Image → Principled + Noise → Map Range → Roughness),
но пренаписваме изцяло като истински add-on с proper `bpy.props` анотации, пакетна структура,
UV/Object режими, разделени Mapping-и за текстура и за шума, ориентация на фладера,
persist-нати настройки върху node tree-а + sidebar панел.

---

## 1. Цели (Definition of Done)

- [x] **F1** — Зареждане на локална картинка (`.webp`, `.png`, `.jpg`, `.jpeg`, `.tif`, `.bmp`) в `ShaderNodeTexImage` с `sRGB`.
- [x] **F2** — Автоматично свързване към `Principled BSDF → Base Color` (+ `Alpha`, ако картинката има alpha канал).
- [x] **F3** — Реален мащаб в метри: **UV режим** (1 UV единица = цялата плоча) и **Object режим**
      (Object координати, мащаб = 1/размер на плочата → текстурата не зависи от UV-та на обекта).
      Пресети за плочи: EGGER 2800×2070 mm, 4100×1200 mm (HPL), 1000×1000 mm, custom.
- [x] **F4** — Ориентация на фладера: 0° / 90° / 180° / 270° + flip по X/Y (защото посоката на фладера
      трябва да съвпада между всички детайли на гардероба).
- [x] **F5** — Лека Roughness вариация: `Noise Texture → Map Range` (clamp), отделен Mapping за шума,
      контрол на мащаб/Z-канал/контраст/база.
- [x] **F6** — Реализъм на ламината: микро bump от същия noise (опция), `Specular IOR Level`, `Coat` (опция),
      маска по luminance на картинката (опция — тъмните жилки са матови, светлите — лъскави).
- [x] **F7** — Назначаване на материала на активния обект (или само създаване) + автоматично име от името на файла.
- [x] **F8** — Sidebar панел (`3D Viewport` и `Shader Editor`) с всички параметри + бутон „Refresh“,
      който обновява съществуващ материал по зададените стойности (persist върху node tree-а).
- [x] **F9** — Съвместимост с Node Wrangler (да не се бърка с неговите оператори и labels; подредба на възлите
      такава, че NW `Ctrl+T`, `Ctrl+Shift+T`, `Alt+S`, `Alt+X` да работят върху нашия сетъп).
- [x] **F10** — Опция „Pack image“ (за .blend файлове, които се местят между машини).
- [x] **F11** — Без грешки при `--background` и при `Install from Disk`; чист `unregister()`.
- [x] **F12** — Тест-скрипт `tests/run_tests.py`, който се пуска headless и валидира всяка от горните точки.

## 2. Извън обхват (засега)

- Сваляне на картинки директно от сайта на EGGER (CDN URL-ите са променливи, има и ToS) — Phase 2.
- N-Panel каталог с декори и thumbnails — Phase 2.
- Автоматично генериране на Normal/Roughness/AO карти от една снимка — Phase 3.
- UV разгъване на гардероба (това си остава стандартен Blender workflow / Box UV).

---

## 3. Структура на проекта

```
decor_material/
├─ TODO.md
├─ README.md
├─ decor_material.py                 # СТАРИЯТ скрипт — оставен за референция (не се инсталира)
├─ decor_material_addon/             # ← тази папка се архивира и се инсталира
│  ├─ __init__.py                    # bl_info, register/unregister
│  ├─ constants.py                   # пресети (плочи), формати, версия helper-и
│  ├─ properties.py                  # PropertyGroup + Scene pointer
│  ├─ material_builder.py            # чистата логика: изгражда/обновява node tree
│  ├─ operators.py                   # DECOR_OT_create_from_image / _refresh / _apply_to_selected
│  └─ ui.py                          # панели: 3D Viewport + Shader Editor
├─ tests/
│  ├─ run_tests.py                   # headless тест-рънър
│  └─ assets/                        # тестови изображения
└─ decor_library/ (опционално, Phase 2)
```

## 4. Дизайн на node графа (v1)

```
UV/Object ──► Mapping_Tex ──► Image Texture(sRGB) ──┬─► Base Color
 (мащаб 1/плоча,                                     └─► Alpha (опция)
  rotation = фладер)

Mapping_Tex ──► Mapping_Noise (собствен мащаб) ──► Noise Texture ──► Map Range (clamp)
                                                                 ├─► Roughness
                                                                 └─► Bump (микро, опция)
```

- `Mapping_Tex.vector_type` = `POINT` в UV режим / `TEXTURE` в Object режим.
- Rotation по Z = ориентация на фладера.
- Шумът ползва същите координати (за да е „закован“ за декора), но със собствен мащаб в брой повторения.
- Всички стойности се пазят и в `node_tree["decormat_*"]` IDProperties → панелът може да обнови материала
  и след презареждане на .blend.

---

## 5. План по стъпки

### Phase 1 — MVP (ЗАВЪРШЕНА ✅)
- [x] Анализ на стария скрипт и на API-то на Blender 5.2 (socket имена, colorspace, оператори)
- [x] `constants.py` — пресети за плочи, разширения, helper-и
- [x] `properties.py` — `DecorMaterialSettings` PropertyGroup (път до картинка, плоча, ориентация, roughness, realism)
- [x] `material_builder.py` — `create_decor_material()` (идемпотентен: създава или обновява)
- [x] `operators.py` — `decor.create_from_image` (file browser), `decor.refresh_material`, `decor.load_from_material`, `decor.apply_to_selected`
- [x] `ui.py` — панели в 3D Viewport (`N > Decor Mat`) и Shader Editor (`N > Decor Mat`)
- [x] `__init__.py` — `bl_info`, регистрация, cleanup при unregister
- [x] `tests/run_tests.py` — headless валидация: **151/151 проверки минават на Blender 5.2.3**
- [x] **Живи настройки** — Roughness / Variation / Specular / Coat (+ Coat Roughness) се прилагат
      моментално през `update=` колбек, без Refresh (важно за Rendered изглед)
- [x] `tests/render_live_check.py` — доказва с рендер преди/след, че слайдерите пипат материала без Refresh
- [x] `tests/check_addon_pipeline.py` — инсталация/включване/изключване през реалния pipeline
- [x] `tests/check_zip_install.py` — инсталация от `dist/*.zip` (еквивалент на Install from Disk)
- [x] `tests/render_preview.py` — рендер с реален EGGER `.webp` (1440×810) в `tests/output/`
- [x] `tools/make_zip.py` → `dist/decor_material_addon-1.0.0.zip`
- [x] `README.md` — инсталация и употреба (бг)

**Намерени и поправени бъгове по време на тестовете:**
- `_get_or_new()` хващаше `Decor Principled.001` — при преименуване Blender дедупликира имената →
  оставаха дублирани `Principled BSDF` / `Material Output`. Сега имената се освобождават преди
  преименуване + изтриване на излишните default възли.
- `image.colors` не съществува (`channels`/`alpha_mode`) → alpha се свързва само при реален alpha канал.
- `bpy.ops` връща `CANCELLED` при `report({'ERROR'})` → за нормални ситуации (липсва файл,
  няма материал) се ползва `WARNING`.
- `invoke()` презаписваше размера на плочата с default-а на оператора (2.80) →
  размерът е `0.0` по подразбиране и се наследява от панела.
- `pack_image = False` не разопаковаше вече зареден image datablock (check_existing) → сега
  се разопакова изрично.
- `space_data.id` в Shader Editor е **node tree**, не материалът; `node_tree.id_data` също сочи
  към дървото в 5.x → материалът се намира чрез `bpy.data.materials` lookup по pointer.

**Проверено с реалния EGGER `.webp`:**
`size=(1440, 810)`, `format=WEBP`, `colorspace=sRGB`, `packed=True`, 10 възела, 12 връзки.


### Phase 2 — Workflow удобства
- [ ] Библиотека с декори (`decor_library/`) + панел с thumbnails
- [ ] Един image datablock за всички материали на един декор („link image data“)
- [ ] Пресет за EGGER декор по код (H1334, U702, F274…) с правилен размер на плочата
- [ ] Batch: един клик → материал за всички избрани обекти от един декор
- [ ] Автоматично завъртане на фладера по дългата страна на детайла

### Phase 3 — Реализъм
- [ ] Генериране на Normal map от luminance (Sobel) за микроструктура
- [ ] Опционален Ambient Occlusion от картинката
- [ ] Тестова сцена (гардероб) за визуална проверка + рендер сравнение
- [ ] Експорт на материала като Asset Browser asset

---

## 6. Тест план (`tests/run_tests.py`, headless)

Стартиране:
```powershell
& 'V:\installed\blender-5.2.3-windows-x64\blender.exe' --background --factory-startup --python tests\run_tests.py
```

Проверки:
1. Add-on-ът се регистрира без изключение (`register()` / `unregister()` / повторно `register()`).
2. `bl_info["blender"]` е валиден кортеж и <= текущата версия.
3. Операторът създава материал с очакваните възли и връзки (Base Color ← Image, Roughness ← Map Range).
4. Image е с `sRGB`, правилен `filepath`, и (опция) е packed.
5. Мащаб: Object режим → `Mapping.Scale == (1/w, 1/h, 1)`; UV режим → `vector_type == 'POINT'`.
6. Ориентация: 90° → `Mapping.Rotation.z == pi/2`; flip X → отрицателен `Scale.x`.
7. Map Range е с clamp и `To Min/Max` в [0, 1]; noise Mapping е с различен мащаб от текстурния.
8. Назначаване на активен обект; повторно извикване не дублира възли (идемпотентност).
9. `refresh` променя материала според новите настройки.
10. Работа без активен обект не гърми.

---

## 7. Бележки / открития от Blender 5.2.3

- `Principled BSDF` inputs (5.2): `Base Color, Metallic, Roughness, IOR, Alpha, Thin Wall, Normal, Weight,
  Diffuse Roughness, Subsurface *, Specular IOR Level, Specular Tint, Anisotropic *, Transmission Weight,
  Coat *, Sheen *, Emission Color, Emission Strength, Thin Film *`
  → ползваме **имена**, не индекси (индексите се менят между версии).
- `Map Range`: inputs `Value, From Min, From Max, To Min, To Max, Steps`; има `clamp` property.
- `Mapping`: `vector_type` ∈ `POINT | TEXTURE | VECTOR | NORMAL`.
- `ShaderNodeTexImage.interpolation` ∈ `Linear | Closest | Cubic | Smart`.
- Colorspaces `sRGB` и `Non-Color` са налични.
- `bpy.data.images.load(..., check_existing=True)` връща **същия** datablock → безопасно за много материали.
- `.webp` се зарежда коректно (тествано с реалния EGGER файл, 1440×810, `file_format = 'WEBP'`).
- Node Wrangler е **вграден като core add-on** в 5.2 (`addons_core/node_wrangler`), включва се с
  `addon_utils.enable("node_wrangler")`; ID-та: `node.nw_select_parent_child`, `node.nw_swap_links`,
  `node.nw_add_textures_for_principled` (Ctrl+Shift+T), `node.nw_add_texture` (Ctrl+T), `node.nw_reset_nodes`.
  Панелът му е `NODE_PT_nw_node_wrangler` в категория „Node Wrangler“ → нашата категория е отделна.
- `Material.use_nodes` е deprecated в 5.x (премахва се в 6.0) → подаваме го условно.
- Blender 5.2 идва с Python 3.13.


