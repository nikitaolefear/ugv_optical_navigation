# CURSOR | DAY 33 — WINDOWS SSH ACCEPTANCE

**Дата:** 2026-12-03  
**Гілка:** `feature/ugv-day33-network-acceptance`  
**База:** `1a3292eec95367c5d6d2828fd518f9f594848f13`  
**Stage B pin (не переганявся):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Pi:** read-only (лише BatchMode діагностика; без змін конфігурації)

## Обмеження

- Приватний ключ не виводився і не копіювався.
- `known_hosts` не змінювався для обходу host key.
- `StrictHostKeyChecking` не вимикався.
- Конфігурацію SSH / роутер / Pi не змінювали без дозволу оператора.
- Невдалі спроби входу не повторювались серіями.

---

## 1. Windows OpenSSH client

| Перевірка | Результат |
|---|---|
| Клієнт | OpenSSH_for_Windows_9.5p2, LibreSSL 3.8.2 |
| SSH config | `Host raspberrypi` → `HostName raspberrypi.local`, `User ugvs2`, `Port 22`, `IdentityFile ~/.ssh/id_ed25519` |
| Identity на диску | `~/.ssh/id_ed25519` (+ `.pub`) присутні |
| ssh-agent | **Stopped / StartType=Disabled** |
| Pubkey fingerprint | `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM` (`ugv-backup-windows`, ED25519) |
| DNS/mDNS `raspberrypi.local` | A=`192.168.110.60`; AAAA=`fe80::a152:da40:20e4:6d64` |
| TCP 22 (IPv4 `.60`) | **reachable** |
| TCP 22 (via `.local`) | **reachable** (клієнт віддав перевагу link-local IPv6) |
| Host key (сервер) | `ssh-ed25519 SHA256:p4xLN7mGcFMBcqxBYS9JpcYW5fXP+a1gqG5RJ88q4/M` — збіг з `known_hosts` |
| Вибір identity клієнтом | Offered / accepted: `id_ed25519` fingerprint вище |
| Pi `authorized_keys` | той самий fingerprint `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM` |

## 2. Verbose BatchMode (один прогін)

На операторському Windows-хості:

```
ssh -o BatchMode=yes raspberrypi → AUTH OK (publickey)
ssh -F NUL -o BatchMode=yes ugvs2@192.168.110.60 → AUTH OK (default id_ed25519)
```

`Server accepts key` для `id_ed25519` / `P2js…FrM`.  
Без будь-якої identity (`IdentityFile` порожній / відсутній ключ) — очікувано `Permission denied (publickey,password)` у BatchMode.

## 3. Узгодження fingerprint з Codex

| Джерело | Fingerprint |
|---|---|
| Windows `id_ed25519.pub` | `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM` |
| Pi `~/.ssh/authorized_keys` (read-only) | `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM` |

**Узгоджено.**

## 4. Мінімальна причина історичного BatchMode failure

**Контекст Codex DAY 32** (`INITIAL-STATE.md`):  
`BatchMode для ugvs2 відхилено на автентифікації` при `raspberrypi.local → 192.168.110.60`, після чого діагностику робили локально на Pi.

**На поточному Windows оператора BatchMode PASS.** Мережа 22/TCP, host key і `authorized_keys` у порядку.

**Мінімальна причина відмови штатного recorder/Codex-сеансу:**  
сеанс, що викликав `ssh -o BatchMode=yes` **не мав доступного відповідного приватного ключа** (інший профіль / середовище агента / відсутній `--identity`), а BatchMode забороняє password prompt → `Permission denied`.

Підтвердження коду recorder (`DAY 31/integration/hold_stability_recorder.py`):

- default host: `ugvs2@192.168.110.60`
- `-i` додається **лише** якщо передано `--identity`
- інакше покладається на default identities / agent

`ssh-agent` на Windows **Disabled** — це не блокер, поки `~/.ssh/id_ed25519` лежить у профілі користувача, з якого стартує recorder. Якщо процес іде з іншого профілю або без файлу ключа — BatchMode падає.

Додатковий ризик (не root cause auth сьогодні): клієнт для `raspberrypi.local` обирає **IPv6 link-local** першим; інструменти без scope/IPv6 можуть плутатись. Стабільніше: `AddressFamily inet` або IP `192.168.110.60`.

## 5. Відновлення доступу (без змін конфіг без дозволу)

| Дія | Статус |
|---|---|
| Запускати recorder з профілю, де є `~/.ssh/id_ed25519` | **достатньо зараз** |
| Або `--identity` на шлях до того ж ключа | рекомендовано для скриптів |
| Host alias `raspberrypi` (вже в config) | OK |
| Увімкнути ssh-agent | **не потрібно** для поточного ключа; лише з дозволу оператора |
| Змінювати `known_hosts` / StrictHostKeyChecking | **заборонено** |
| Копіювати приватний ключ у GitHub / звіти | **заборонено** |

**Вердикт SSH authenticated (цей Windows host):** **PASS**  
**Вердикт «Codex/чужий сеанс без ключа»:** очікуваний FAIL до передачі identity у той сеанс.

## 6. Pi

Жодних змін конфігурації Pi, sshd, nginx, Owner, Pixhawk з Cursor.

КІНЕЦЬ WINDOWS-SSH-ACCEPTANCE
