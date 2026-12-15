# DAY44 — відновлення Owner

Виконано погоджений сценарій із d41992afe658ff7b8739f2d24e9b016e431bffdd після sudo -n PASS. Перший запуск перервався на set через CRLF у PowerShell pipe до зміни стану. Повтор передав точні Git-байти. Оригінальний drop-in збережено в /var/lib/ugv-day44-owner-recovery.u4qhrIGU/original.conf, SHA256 cfd7c9ad17840ee576cade32f01bf46f82fecc6512cdee65ee6846fcbf5e757f.

Boot 70186241-b128-4f9c-8ef1-1a6e9358c987. Owner active PID3099, NRestarts0, єдиний holder ttyACM1. HOLD/DISARMED свіжі, APPLY 999/999 свіжий, STOP true, inhibit присутній, movement false. SERVICE MODE і bench inactive, черга порожня, suppression false. C/D RTData недоступна. Фізичне положення гальм підтверджувалося оператором для відновлення, окремого нового механічного виміру не було.

Приватний owner-recovery-post.json SHA256 e901d2d4286514c4e8588d6b6f0f736a5bc5f4da0a4ad6b20621773def7a3b2f. Lua + Owner install не виконано. Для окремого захищеного встановлення потрібні перевірені staging і backup перед записом. Запис Lua на FC і підтвердження активного Lua є окремими контрольними точками. Motor Test лишається заблокованим.
