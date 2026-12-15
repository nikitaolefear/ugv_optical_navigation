# DAY44 — RC link, VisOdom та стендовий допуск

Двигуни від'єднані. Короткий Owner read-only зріз: RC повідомлення мають age 0.92 с та RSSI 255 (значення RSSI невідоме), FC повідомляє Radio failsafe on. Оператору передано запит увімкнути правильну модель, залишити нейтраль і підтвердити ELRS link. Свіже підтвердження відновлення RC ще не отримано. Поодинокі RC пакети не є доказом здорового link.

VisOdom not healthy відповідає відсутності потоку ExternalNav: tx_enabled=false, sent=0. Окремий upstream blocker: camera_thread_alive=true, але marker=null, optical_measurement=null, finite_pose_count=0, pose_fresh=false, alignment_verified=false, NO_CURRENT_VALID_POSE. Точну фізичну причину невиявлення маркера цей зріз не встановлює. Спочатку підтвердити видимість штатного маркера й свіжу pose у observe-only та штатне вирівнювання. TX ще не запитували. Чинний hold_runner прямо виключає externalnav_tx у функціональному brake профілі. Одночасний штатний WEB MANUAL + ExternalNav TX цим профілем не підтверджено.

У доступних STATUSTEXT не було UGVB_HOLD_RX та іншого сигналу, що ідентифікує саме нову версію Lua. S3SRC1 належить observer. Навіть UGVB_HOLD_RX WEB_MANUAL є і в попередній реалізації, отже не розрізняє ці версії. Відмінна поведінка кандидата стосується timed MT permit, який у цьому допуску не відкриваємо. Runtime identity залишається UNCONFIRMED.

Поточний Owner HOLD/DISARMED, SERVICE MODE inactive, permit відсутній. WEB MANUAL вимагає окремого boot-bound допуску після усунення підтверджених блокерів. Motor Test заблоковано. ARM, RELEASE, Motor Test, ExternalNav TX, зміни параметрів і restart не виконувалися.

Приватний rc-visodom-readonly.json SHA256 16d4f30bb878ae50afae83a169f499ed6b61b7cbf93b13db7c111463ab33ee0b.
