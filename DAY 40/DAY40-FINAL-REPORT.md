# ЗВІТ CODEX LOCAL | DAY40 FINAL

11.12.2026. **DAY40 CLOSED — YES. STAGE B INSTALLED — YES. POST-INSTALL ACCEPTANCE — PASS. TRANSACTION — ACCEPTED. PHYSICAL BRAKE ACCEPTANCE — DEFERRED TO DAY41. LIVE MOTION — BLOCKED.**

## Приймальні результати

- POWER1 operational acceptance і 35MIN USB stability — PASS за погодженим baseline. DAY40 exclusive readback — PASS: з джерела 1/1 отримано UGVB_APPLY_ONLY=1 та UGVB_SERVICE=0. Перехід у HOLD — PASS, POST_RESTORE_60S_PASS. Попередній звіт про блокування неінтерактивного sudo збережено. Пізніший PASS readback зафіксовано у звіті переходу.
- Перший DAY40 35MIN HOLD — FAIL: 1783,766 с і gap 5,078 с при ліміті 5 с. Після усунення SSH round-trip для кожної вибірки окремий повний прогін — **PASS**, 2100,251 с, 1051/1051, максимальний gap 2,216 с, 7 checkpoints PASS.
- Погоджений Stage B ZIP і root staging підтверджено. Початкові спроби зупинилися на sudo та CRLF inventory. Однорядкове виправлення нормалізувало лише потік імен; sealed ZIP, manifest та installer збережено. Повторна спроба пройшла source 63/63, staged 35/35, mutable backup і Windows SHA256 7/7, installer exit 0.
- Первинний блок A завершився exit 1 після запуску служб: backend listener ще не був готовий. D завершився на порожньому результаті пошуку процесів. Rollback не виконано. Offline виправлення A/D додали обмежене очікування listener та коректний порожній результат пошуку. Виправлені A/D на Pi не запускалися.
- Post-install C та pinned HTTPS пройшли. Read-only observation — **61,363 с, 28/28**, максимальний gap 2,358 с, HTTPS 8/8. Окремим operator-approved reconciliation під чинним lock закрито POST_PENDING → ACCEPTED о 14:34:18 UTC. Історичний exit 1 збережено. Candidate 10/10, dependencies 5/5, recovery 2/2. Installed Owner IPC SHA256 **c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf**. Повний перелік live target SHA збережено в приватному root reconciliation evidence на Windows.
- Підготовлено і опубліковано картку фізичного тесту. HOLD-only повертає BRAKE_SERVICE_REQUIRED. Підтвердження активних FC Lua/модулів, свіжого профілю та погодженої процедури переходу й повернення залишаються відкритими. Фізичний тест не проводився.

## Фінальний snapshot

11.12.2026, 14:40:39 UTC. Pi boot 405333c7-30c0-45ee-aedb-6fcb3f08fd68. Owner 240446, єдиний serial owner. Gateway 240445, auth 240444, усі active/running, NRestarts=0. FC uptime 20244918 мс без регресії, HEARTBEAT 0,294 с, HOLD/DISARMED, свіжий PWM 999/999, STOP і trusted inhibit активні, рух і STOP RESET заблоковані, RELEASE BRAKE_SERVICE_REQUIRED, ExternalNav observe-only OFF/0. HTTPS 200 через pinned Root CA v2. USB events 0. Фактичний вільний простір на / — **3658530816 bytes (3,407 GiB)**. Production після приймання не змінювався.

## Збережені GitHub refs

| Гілка | Remote SHA на checkpoint |
|---|---|
| feature/ugv-day40-exclusive-readback | 0baef443979b3b18e2e7022fafdc0a0604562e83 |
| feature/ugv-day40-exclusive-hold-transition | 2049961bca92bde944f7e15656e71f8fcf0dde1e |
| feature/ugv-day40-hold-35min-acceptance | 51c1e29c39cf433dac1dedbc492f28b51b88f88b |
| feature/ugv-day40-hold-35min-acceptance-retry | 88e3cb0ba6b2415f8e5648d9055f8dc18dd837da |
| feature/ugv-day40-stage-b-live-installation | e8f1254c3a7a24087b45a76dbd61ae64e2b5ba1f |
| feature/ugv-day40-physical-brake-acceptance-admission | 01299d30c336c912e678134fafbf92f7c26762c5 |
| main, прочитано для звірки | da29dd7d69333b7055c2aa26d1040a291973d80e |

Історія дефектів та повторних спроб збережена в [Stage B report](STAGE-B-LIVE-INSTALLATION.md): b53d87ffe228e5b364297ca37eda78327be6d5c7 (CRLF), 059de07a4aecd0fcd2a519cfa6e2540b2d9f0aed (виправлення), cdb5f9f1b19bf72122dc7957c266ff8fe5c92936 (POST_PENDING), da139ef64d83e751922ccd1f2c13f859634acd1b (acceptance та offline A/D), e8f1254c3a7a24087b45a76dbd61ae64e2b5ba1f (ACCEPTED). Backup checkpoint базується на гілці operator admission, а незалежні feature refs збережено без merge.

## Приватні докази та DAY41

Windows: C:/Users/user/Documents/UGV-Day40-secure-20261211/ з каталогами exclusive-readback, hold-transition, hold-acceptance, stage-b-installation і stage-b-mutable. Stage B static tar залишився в C:/Users/user/Documents/UGV-Day39-secure-20261210/stage-b-preinstall/. Фінальні файли day40-final-live-*.json і day40-final-https.txt лежать у stage-b-installation. Приватні архіви, SQLite, ключі й журнали залишилися на Windows.

Почати з [DAY41 handover](DAY41-HANDOVER.md), [плану виконання](DAY41-PHYSICAL-BRAKE-EXECUTION-PLAN.md) і [картки оператора](PHYSICAL-BRAKE-ACCEPTANCE-ADMISSION.md). Готовність документів підтверджено. Допуск до живої активації залежить від Lua/profile readback та погодженої процедури переходу.
