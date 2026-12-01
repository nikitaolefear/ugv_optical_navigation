CODEX | DAY 31

# Пакет pose-tap

З кореня репозиторію виконати `bash 'DAY 31/pose-tap/build.sh' /tmp/day31-pose-package`.
Збірка створює автономну теку з інсталятором, патчем, записувачем, аналізатором
і контрольними сумами. Вона не читає гальмівний патч і не потребує його встановлення.
Патч охоплює лише `optical/owner_optical_worker.py` і `owner/stop_latch_test/externalnav.py`.

У теці зібраного пакета перевірити `sha256sum -c SHA256SUMS`. У командах нижче
підставити фактичний шлях активного Owner. `stage` лише читає ці два файли
і створює приватний комплект для встановлення й відкату. Зберегти комплект до
закінчення тесту. За розбіжності SHA потрібне окреме перенесення патча.

```sh
payload=/var/lib/ugv-day30-4e59f5a/payload
bundle=/var/tmp/day31-pose-bundle
python3 install_owner_pose_tap.py stage --payload "$payload" --bundle "$bundle"
```

Після погодження сервісного вікна оператор зупиняє штатний Owner. Команди
нижче потребують неактивного `ugv-hmi.service`. Інсталятор повторно перевіряє
базові й кінцеві SHA, зберігає права файлів і відновлює вже замінені файли при
звичайній помилці під час операції.

```sh
sudo python3 install_owner_pose_tap.py install --payload "$payload" --bundle "$bundle"
# Для відкату знову зупинити Owner в погоджене вікно:
sudo python3 install_owner_pose_tap.py rollback --payload "$payload" --bundle "$bundle"
```

Після встановлення окремо погодити запуск у observe-only та перевірити
`/api/externalnav` на loopback, свіже поле `pose_tap`, `tx_enabled=false` і
`sent=0`. Перед переходом до фізичного проходу потрібен окремий допуск.

КІНЕЦЬ ЗВІТУ CODEX.
