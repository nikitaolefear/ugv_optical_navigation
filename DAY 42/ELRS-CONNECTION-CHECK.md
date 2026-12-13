# DAY42 — PRACTICAL ELRS CONNECTION CHECK

**RC MANUAL READINESS — BLOCKED. LIVE MOTION — BLOCKED.** Baseline [CODEX CLOUD 20fe2e01](https://github.com/nikitaolefear/ugv_optical_navigation/blob/20fe2e01b1ae6c4a20826dd7a675a5c9cfbcd9cd/DAY%2042/NATIVE-MANUAL-COMMISSIONING.md) прочитано. Локальний pinned SSH пройшов. Оператор підтвердив, що ELRS фізично підключений, а фіксація, C/D ізоляція та незалежний STOP чинні. Згодом оператор підтвердив RF link на пульті.

У 10-секундному пасивному Owner записі було 11/11 різних FC RC timestamps та 0/11 вибірок із валідними значеннями каналів. Останній вік RC пакета 0,570 с, RSSI 255, SYS_STATUS RC present/enabled/health — false/false/false. FC повторно повідомив PreArm: Radio failsafe on, останній запис віком 0,691 с. Це підтверджує відсутність придатного RC вводу на FC на початку запису. Відхилення стіків, нейтраль та контрольовану втрату лінку не перевірено через відсутність валідного сигналу та непідтверджену карту каналів.

На початку HOLD/DISARMED, STOP latched, movement false, PWM999/999 fresh, RELEASE BRAKE_SERVICE_REQUIRED, ExternalNav OFF/0. Жодної команди керування, зміни параметрів, зупинки Owner чи другого serial не було. Приватний JSONL Windows у DAY42 startup має SHA256 138cd415e9ba12c90a189af75bfc667ed177d4836a8adf8e73e6bebb526ecb38.

Після підтвердження RF link Owner показав 16 каналів, RC present/enabled/health=true/true/true. У 6/6 наступних вибірках CH3=1496 мкс, RC health=true, FC **MANUAL/DISARMED**, STOP latched, PWM999/999, movement false, RESET unavailable, ExternalNav OFF/0. Спостережено зміну HOLD → MANUAL після появи RC; точний тригер не доведено, SET_MODE не надсилався. Функціональний збіг CH3 з газом і нейтраль не прийнято без свіжого RCMAP/trim і керованого зразка. Відсутність канального вводу на початку та подальше відновлення є спостереженням, а не контрольованим тестом втрати RF. Наступні дії з пультом припинено. Follow-up Windows JSONL SHA256 e779ffebc99f2604828d5b83858cf78b56a18fc8798058009a0462ecc582d5cc.

## Параметри, межі та безпечна підготовка

Owner показав кешовані FS_ACTION=0 і MODE_CH=6, віком близько 2507–2509 с. Свіжий readback RC failsafe не підтверджено. FS_THR_ENABLE, FS_THR_VALUE, FS_TIMEOUT, FS_OPTIONS, RC_FS_TIMEOUT, RC_OPTIONS, RCMAP_THROTTLE/ROLL і MOT_THR_MAX відсутні. Індикація Radio failsafe засвідчує виявлення стану FC, а фактична реакція тяги після втрати зв'язку невідома.

Owner залишається у HOLD-only профілі та показує movement=false, хоча FC змінив режим на MANUAL. Ліміт ±0.02 зі Stage C/D traction candidate не є виміряним або доведеним лімітом native RC MANUAL. Передній GPIO17 STOP у погоджених матеріалах має шлях Pi → Owner. Пряме припинення обох приводів незалежно від Pi не перевірене.

1. Зберігати платформу зафіксованою і C/D фізично ізольованими. Не перемикати пульт, не вимикати його для тесту втрати сигналу. Перед подальшим live gate підтвердити актуальні MODE_CH/MODE1…6 та узгодити штатне відновлення HOLD у присутності RC. Поточний HOLD gate не переноситься на MANUAL.
2. До будь-яких проб отримати свіжий readback RCMAP_THROTTLE/ROLL, RCn_MIN/MAX/TRIM/DZ/REVERSED, RCn_OPTION, MODE_CH/MODE1…6, RC_OPTIONS, FS_THR_ENABLE/VALUE, FS_TIMEOUT, FS_ACTION, FS_OPTIONS, RC_FS_TIMEOUT за наявності, MOT_THR_MAX та SERVOx_FUNCTION/межі. Наявний Owner не повертає весь перелік. Потрібне окремо погоджене штатне read-only вікно, якщо власний діагностичний інтерфейс FC не може це надати. Історичні значення не застосовувати.
3. Для окремого налаштування погодити карту газу та нейтраль trim ± deadzone, неперетин режиму/ARM/гальм/STOP, реакцію FC на втрату сигналу з припиненням тяги та забороною auto-resume, незалежне відсікання обох C/D, fail-closed поведінку при STOP/inhibit, заборону кермування в першому прямолінійному тесті й реальну межу duty на обох приводах. Значення для запису залежать від підтвердженої конфігурації, тому не встановлювались.
4. Лише після валідних RC кадрів і звірки карти допускаються окремі тести нейтралі, дрібних відхилень газу та втрати RF за фізичної ізоляції тяги. Якщо повернення лінку може змінити режим, залишатися на пасивному спостереженні. Фізичне приймання гальм і допуск руху залишаються окремими.

PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.
