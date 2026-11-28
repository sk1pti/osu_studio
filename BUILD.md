# Сборка и выпуск osu! Studio

## 1. Сборка папки (Windows)
```
build_exe.bat
```
Результат: `dist\osu_studio\osu_studio.exe` (+ библиотеки рядом). Запускается без Python.
Данные пользователя хранятся в `%APPDATA%\osu_studio`.

## Запуск с рабочего стола без возни с файлами

**Вариант А — установщик (рекомендуется).** Запустите `osu_studio_setup_X.Y.Z.exe`. На шаге «Дополнительно»
отметьте «Создать значок на рабочем столе». Программа установится в `Program Files`, данные хранятся в `%APPDATA%`.

**Вариант Б — портативная сборка.** После `build_exe.bat` запустите `create_shortcut.bat` в корне проекта:
он создаст ярлык `osu! Studio PRO` на рабочем столе, указывающий на `dist\osu_studio\osu_studio.exe`.
Папку `dist\osu_studio` при этом нельзя переносить: ярлык привязан к её месту.

## 2. Установщик
Нужен Inno Setup 6 (https://jrsoftware.org/isinfo.php). `build_exe.bat` вызовет его сам.
Итог: `dist\installer\osu_studio_setup_<версия>.exe`.

## 3. Выпуск обновления
1. Подними версию в `studio_pro\config.py` (`APP_VERSION`) — больше нигде. `build_exe.bat` и установщик берут её оттуда, а workflow проверяет совпадение с тегом.
2. Собери установщик.
3. Создай релиз на GitHub, прикрепи `osu_studio_setup_<версия>.exe`.
4. Сгенерируй манифест:
   ```
   python make_manifest.py dist\installer\osu_studio_setup_X.Y.Z.exe --version X.Y.Z ^
     --url https://github.com/sk1pti/osu_studio/releases/download/vX.Y.Z/osu_studio_setup_X.Y.Z.exe ^
     --notes "что нового"
   ```
5. Загрузи `latest.json` в релиз как отдельный файл. Адрес в `config.py` (`UPDATE_MANIFEST_URL`)
   должен указывать на `.../releases/latest/download/latest.json`.
6. Замени `sk1pti` в `config.py` на свой логин GitHub.

## Что не сделано (нужно до публичного релиза)
- **Подпись кода.** Без сертификата Windows SmartScreen предупреждает о неизвестном издателе.
  Подписать можно `signtool` сертификатом (платный, ~100 $/год).
- **Откат.** Предыдущая версия не хранится; при плохом обновлении пользователь ставит старую вручную.

## Подпись через SignPath (бесплатно для open source)

Автоматизация уже в репозитории: `.github/workflows/release.yml`, `.signpath/artifact-configuration.xml`,
`CODE_SIGNING_POLICY.md`. Чтобы она заработала, нужно сделать вручную:

1. **Репозиторий на GitHub, публичный, с OSI-лицензией** (в архиве — добавь `LICENSE`, например MIT).
2. **Включить 2FA** на GitHub для всех, у кого есть доступ.
3. **Опубликовать неподписанный релиз** (тег вида `vX.Y.Z`) — SignPath подписывает только существующие релизы.
4. **Подать заявку** на https://signpath.org/apply.html. Укажи ссылку на репозиторий и релиз.
5. **Дождаться одобрения.** После него в веб-портале SignPath:
   - создать проект, signing policy и artifact configuration (загрузи `.signpath/artifact-configuration.xml`);
   - создать CI-пользователя и API-токен.
6. **В GitHub** (Settings → Secrets and variables → Actions):
   - secret `SIGNPATH_API_TOKEN`;
   - variables `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_SIGNING_POLICY_SLUG`, `SIGNPATH_ARTIFACT_CONFIG_SLUG`.
7. **Создать environment `signing`** (Settings → Environments) с обязательным ревьюером — это и есть ручное одобрение каждой подписи.
8. **Заменить `sk1pti`** в `config.py` и в `UPDATE_MANIFEST_URL`.
9. **Выпуск:** `git tag vX.Y.Z && git push --tags`, где X.Y.Z — версия из `config.py`. Workflow соберёт, подпишет, создаст манифест и релиз.

Важно: хеш подписанного файла отличается от неподписанного, поэтому `latest.json` формируется
уже после подписи (так сделано в workflow). Не публикуй манифест вручную с хешем неподписанного файла.

Замечания, которые стоит проверить в портале SignPath:
- Схема `artifact-configuration.xml` и имена входов action `signpath/github-action-submit-signing-request`
  сверяются с актуальной документацией https://docs.signpath.io/ — я писал по описанию программы и
  могу разойтись в деталях.
- Подписывается только установщик. Программа внутри него (`osu_studio.exe`) не подписана отдельно.
  Для лучшей совместимости с антивирусами можно добавить подпись exe в тот же запрос, дополнив конфиг.

## Релизная сборка (одна команда)

Запустите `build_release.bat` в корне проекта. Скрипт по порядку:
1. Проверяет релиз `tools\release_check.py`: версии совпадают, личных данных и секретов нет, обязательные файлы на месте.
2. Запускает тесты.
3. Собирает `dist\osu_studio\osu_studio.exe` и установщик `osu_studio_setup_X.Y.Z.exe` (нужен Inno Setup 6).
4. Кладёт в `dist\release\` два отдельных файла для загрузки: установщик `osu_studio_setup_X.Y.Z.exe` и архив с исходниками `osu_studio_source_X.Y.Z.zip` (без сборки и личных данных). Также `latest.json` для автообновления и `SHA256.txt` с контрольными суммами обоих файлов.

Если любой шаг не прошёл, сборка останавливается с сообщением. Промежуточные файлы удаляет
`build_release.bat clean`; установщик в `dist\release` при этом сохраняется.

Перед публикацией на GitHub загрузите в релиз `osu_studio_setup_X.Y.Z.exe` и `latest.json`:
адрес из `latest.json` должен открываться без входа в аккаунт.

