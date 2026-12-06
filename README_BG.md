# Decor Material — материали за мебелни детайли от една снимка

Blender add-on, който превръща **една снимка на декор** (EGGER, HPL, ламинат, фурнир…) в
готов, реалистичен материал за ПДЧ/МДФ детайли — с **реален физически мащаб в метри**,
**ориентация на фладера** и лека **вариация на Roughness**, за да има реалистичен отблясък.

Направен по модела на Node Wrangler: един клик и имате работещ node граф, който после
можете да пипате свободно с Node Wrangler (`Ctrl+T`, `Ctrl+Shift+T`, `Alt+S`, `Alt+X`).

[![Гледай урока](https://img.youtube.com/vi/SKzaC8hkYpk/maxresdefault.jpg)](https://youtu.be/SKzaC8hkYpk)

▶️ **[Видео урок в YouTube](https://youtu.be/SKzaC8hkYpk)** — *Decor mat addon for Blender*

> 🇬🇧 Read in English: [README.md](README.md)

- **Изисква Blender 5.x.** Тествано на **5.2.3 LTS** (headless); за Blender 4.x не се поддържа.
- 151 автоматични проверки (`tests/run_tests.py`) минават на 5.2.3.

---

## Инсталация (Install from Disk)

1. Стартирайте Blender.
2. `Edit > Preferences > Add-ons > Install from Disk…`
3. Изберете `decor_material_addon-1.0.0.zip` от [последния release](https://github.com/bained/blender-decor-mat/releases/latest)
   (ако липсва локално: `tools/make_zip.py`).
4. Включете отметката до **Decor Material**.

Панелът се появява на две места:

- **3D Viewport** → `N` → таб **Decor Mat**
- **Shader Editor** → `N` → таб **Decor Mat**

> Може и ръчно: копирайте папката `decor_material_addon/` в
> `…\Blender\<версия>\scripts\addons\` и рестартирайте Blender.

---

## Бърз старт (гардероб от EGGER декор)

1. Свалете снимката на декора от сайта на EGGER (`.webp`, `.png`, `.jpg` работят).
2. Изберете детайла (например вратата на гардероба) и отворете `N > Decor Mat`.
3. **Create Material** → изберете картинката.
4. Настройте:
   - **Board** = `EGGER 2800 x 2070` (или друг размер на плочата),
   - **Grain** = `90°`, ако фладерът трябва да върви вертикално по вратата,
   - **Coords** = `UV` (по подразбиране) или `Object`.
5. Готово — материалът е създаден и назначен на активния обект.

Всички стойности остават в панела, така че после можете да променяте и да натискате
**Refresh Active Material**, без да създавате нов материал.


---

## Какво прави материалът

```
UV / Object ──► Mapping (размер на плочата) ──► Mapping (фладер) ──► Image (sRGB)
                                                                        │
                                          ┌─────────────────────────────┤
                                          ▼                             ▼
                                   Principled BSDF ◄── Base Color   Alpha (ако има)
                                          ▲
                                          │ Roughness / Normal
   Mapping (шум) ──► Noise Texture ──► Map Range (clamp) ──┘
                        └──► Bump (микро-релеф) ──┘
```

- **Base Color** — картинката, в `sRGB`, с `Smart` интерполация (без трептене при повторение).
- **Реален мащаб** — 1 плоча = `Board W x Board H` в метри. `Tiles U/V` казва колко пъти
  декорът се повтаря върху детайла.
- **Фладер** — завъртане 0/90/180/270° + `Flip X/Y`. Важно е, когато детайлите са разкроени
  на различни места в плочата: посоката на фладера трябва да е еднаква по целия гардероб.
- **Roughness вариация** — шум, разтегнат по посока на фладера (`Grain Stretch`), минава през
  `Map Range` с `clamp`, за да не излиза извън [0, 1]. При `Variation = 0` материалът е с
  равномерна Roughness.
- **Микро-релеф** — същият шум влиза в `Bump` за едва доловима структура на ламината.
- **Coat / Specular** — за лъскави (Coat > 0) или матови декор-плочи.

---

## Панелът

| Секция | Какво съдържа |
|--------|----------------|
| **Decor Image** | път до картинката, име на материала, `Pack` |
| **Real World Scale** | размер на плочата (пресети EGGER), W/H, режим на координатите, фладер, `Flip X/Y`, `Tiles U/V` |
| **Laminate Surface** | Roughness, Variation, Specular, Coat, Coat Roughness — **прилагат се моментално** |
| **Roughness Breakup** | Noise Scale, Detail, Grain Stretch, Contrast, Micro Bump |

Бутони: **Create Material**, **Refresh Active Material**, **Apply To Selected**,
**Load Settings From Material**.

### Живи настройки (без Refresh)

**Laminate Surface** (Roughness, Variation, Specular, Coat, Coat Roughness) **и**
**Coord / Grain / Tiles / Flip** се прилагат **веднага**, докато плъзгате слайдер или
избирате стойност от падащо меню. Няма нужда да натискате *Refresh Active Material* —
в **Rendered** изглед промяната се вижда още при движението на мишката.

- Промяната пипа само стойности на socket-и (и една връзка за UV/Object) — не се
  създават/трият възли, така че няма „прекомпилиране“ и трептене на материала.
- **Кой материал се променя?** Първо материалът в активния Shader Editor, после този с
  включен **Pin** (иконата на карфици в Shader Editor), после материалът на активния обект.
  Ако в 3D Viewport е активна лампа или камера → включете **Pin** на материала или
  активирайте детайла, иначе няма кой материал да се обнови.
- Бутонът **Refresh Active Material** си остава за всичко останало (шум, текстура,
  micro bump, пресъздаване на графа).

### Бутонът за създаване и полето за картинка

Полето **Decor Image → Image** е „кой декор ползвам“. Бутонът за създаване се държи
различно в зависимост от това дали вече има картинка:

| Състояние на полето | Какво показва бутонът | Какво прави |
|---|---|---|
| празно / невалиден път | *Choose Image and Create* | отваря файловия браузър и създава материала |
| валидна картинка | *Create Material from Image* | **създава директно** — без втори диалог |

Объркващият „втори браузър“ е премахнат: ако вече си избрал декор горе, бутонът просто
работи с него.

---

## Пресети за плочи

| Име | Размер | За какво |
|-----|--------|----------|
| `EGGER 2800 x 2070` | 2.80 × 2.07 m | стандартна ПДЧ/МДФ плоча |
| `EGGER 2070 x 2800` | 2.07 × 2.80 m | същата, вертикална |
| `EGGER 4100 x 1200` | 4.10 × 1.20 m | HPL / компакт |
| `EGGER 2800 x 1200` | 2.80 × 1.20 m | тънка плоскост |
| `Square 1000 x 1000` | 1.00 × 1.00 m | проби |
| `Custom` | ръчно | каквото въведете |

---

## UV или Object координати?

- **UV** (по подразбиране) — 1 UV единица = цялата плоча. Изисква UV-тата на лицето да са
  в диапазона 0…1 (при `Add > Cube` това е така по подразбиране). Най-предвидимо за разкрой:
  всяка врата получава собствено парче от декора.
- **Object** — координатите са в метри, така че текстурата е „закована“ за обекта и не зависи
  от UV-тата. Изисква `Ctrl+A > Scale` на обекта, иначе мащабът на обекта се умножава по мащаба
  на текстурата.

---

## Настройки, записани в материала

Всички параметри се записват като `IDProperties` върху node tree-а на материала
(`decor_*`), затова:

- **Load Settings From Material** връща настройките в панела дори след презареждане на `.blend`,
- можете да имате няколко материала с различни декор-настройки и да превключвате между тях.

---

## Съвместимост с Node Wrangler

Всички възли са с уникални имена (`Decor …`) и цвят, за да не се бъркат с тези на Node
Wrangler. След като материалът е създаден, можете да:

- `Ctrl+T` — добави `Texture Coordinate` + `Mapping` (ако предпочитате ръчен контрол),
- `Ctrl+Shift+T` — да добавите normal/roughness/AO карти, ако някой ден имате такива,
- `Alt+S` / `Alt+X` — бързи връзки и премахване на възли.


---

## Тестове

```powershell
# 151 проверки (unit + integration, headless)
& 'V:\installed\blender-5.2.3-windows-x64\blender.exe' --background --factory-startup --python tests\run_tests.py

# доказва, че слайдерите се прилагат БЕЗ Refresh (рендер преди/след)
& 'V:\installed\blender-5.2.3-windows-x64\blender.exe' --background --factory-startup --python tests\render_live_check.py

# инсталация / включване / изключване през реалния add-on pipeline
& 'V:\installed\blender-5.2.3-windows-x64\blender.exe' --background --factory-startup --python tests\check_addon_pipeline.py

# инсталация от zip (еквивалент на Install from Disk)
& 'V:\installed\blender-5.2.3-windows-x64\blender.exe' --background --factory-startup --python tests\check_zip_install.py

# синтактична проверка без Blender
& 'V:\installed\blender-5.2.3-windows-x64\5.2\python\bin\python.exe' tools\check_syntax.py
```

Резултатите се записват в `tests/test_results.txt`.
`tests/render_preview.py` прави тестов рендер с реален EGGER `.webp` в `tests/output/`.

---

## Структура

```
decor_material_addon/
├─ __init__.py            bl_info, register / unregister
├─ constants.py           пресети за плочи, формати, версии
├─ properties.py          DecorMaterialSettings (всички настройки)
├─ material_builder.py    изграждане на node графа (идемпотентно) + запис на настройки
├─ operators.py           create / refresh / load / apply
└─ ui.py                  панели в 3D Viewport и Shader Editor
tests/                    headless тестове, zip тест и preview рендер
tools/                    check_syntax.py, make_zip.py
dist/                     готовият за инсталация zip
```

---

## Ограничения (v1)

- Няма автоматично сваляне на декори от сайта на EGGER — картинката се избира локално.
- Няма генериране на Normal/Roughness/AO карти от снимката (само процедурен микро-релеф).
- Няма автоматично разгъване на UV-тата на гардероба — това остава стандартен Blender workflow.
- `Tiles U/V` не са независими от размера на плочата по смисъл: те са „колко пъти да се
  повтори декорът“, докато `Board W/H` е колко е голям един повтор.

---

## Следващи стъпки

Вижте `TODO.md` — Phase 2 (библиотека с декори и thumbnails, batch assign) и
Phase 3 (normal map от luminance, asset browser интеграция).
