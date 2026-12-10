# DAY39 — FINAL REPORT

Дата — 10.12.2026. **DAY39 CLOSED. READY FOR DAY40 — YES.**

## Прийняті результати

| Етап | Результат |
| --- | --- |
| POWER1 operational acceptance | **PASS за підтвердженням оператора**. Зафіксована топологія АКБ → DC-DC → Pixhawk POWER1 з прямим USB Pi → Pixhawk, без змін під час приймання |
| 35MIN USB stability | **PASS** |
| Exclusive readback | **PASS**, UGVB_APPLY_ONLY=1, UGVB_SERVICE=0 |
| LIVE HOLD TRANSITION | **PASS**, POST_RESTORE_60S_PASS |
| 35MIN HOLD ACCEPTANCE | **PASS**, 2102,063 с, 743/743 валідних вибірок, 0 USB events, 0 FC/Pi reboots |
| Stage B staging | **PASS**, source 63/63, staged 35/35, побайтовий збіг pinned manifest і SHA256SUMS |
| Live Stage A baseline | **PASS**, originals 7/7, additions absent 3/3, dependencies 5/5, recovery 2/2, production і unit configuration збіглися до та після staging |
| Windows static backup | **PASS**, 52 файли |
| Stage B live installation / physical brake acceptance / live motion | **NOT RUN / NOT RUN / BLOCKED** |

Операторське приймання POWER1 та запис топології закривають питання, яке окремий 35MIN HOLD report залишив як UNKNOWN на момент його публікації. Physical brake acceptance залишається окремим етапом.

Джерела DAY39 — [HOLD preparation](HOLD-RECORDER-PREPARATION.md), [exclusive readback](EXCLUSIVE-READBACK-TOOL.md), [transition](EXCLUSIVE-HOLD-TRANSITION.md), [35MIN HOLD](HOLD-35MIN-ACCEPTANCE.md), [live staging та backup](STAGE-B-LIVE-STAGING-AND-BACKUP.md).

## GitHub refs

Фактичні remote tips отримано з `git ls-remote` 10.12.2026.

| Гілка | Remote SHA |
| --- | --- |
| `feature/ugv-day39-hold-recorder-preparation` | `b47d26a3a1e0f9e4bb58203f1999db31f5ea1f12` |
| `feature/ugv-day39-exclusive-readback-tool` | `66750bb6d47a216aa0b10ff008256fbf9880029b` |
| `feature/ugv-day39-readback-socket-compatibility` | `2031f346a7df1b26d75a3e3dbe48c5a824d859aa` |
| `feature/ugv-day39-exclusive-hold-transition` | `e2d9613e80c2dcbd5abb3cdb35c469610ab6ff06` |
| `feature/ugv-day39-hold-35min-acceptance` | `27a83605fa9a9251bfb934a9d906103d88de3894` |
| `feature/ugv-day39-stage-b-live-staging` | `1c372703632e87417a17fc27fd2feba3f7bad087` |
| `feature/ugv-day39-first-linear-motion-implementation` | `47d09d792ad37b8b408876cb588a0d55b9eb4009` |
| `feature/ugv-day39-project-statistics` | `9f5e3c3bfe5d0d51b1334ac13453537f4a4373f9` |
| `feature/ugv-day38-stage-d612-startup-completion` | `21e273120d89585a742c094e0e1cf136b79a21f6` |
| `main` | `da29dd7d69333b7055c2aa26d1040a291973d80e` |

D6.12 candidate **pin** — `a18bb6037dfaa5da47cf3d584898c4f507de5b70`. Локально підтверджено, що pin є предком фактичного remote tip `21e2731…`. First linear motion offline і D6.12 залишаються **без незалежного приймання**. Checkpoint спирається на `1c372703632e87417a17fc27fd2feba3f7bad087`; кандидатські гілки збережені окремими refs, merge не робився. Backup branch — `backup/ugv-day39-20261210-local-codex`.

## Приватні докази на Windows

- `C:\Users\user\Documents\UGV-Day39-secure-20261210\stage-b-preinstall\stage-b-preinstall.tar` — SHA-256 `4d800c41316335f82dac2071d9f63d2311b80350d8384266656309b2f10c8a24`. Знову звірено всі сім записів Windows `SHA256SUMS` і source ZIP із посилання у manifest.
- `C:\Users\user\Documents\UGV-Day39-secure-20261210\hold-preparation\hold-2100-20261210-174647.jsonl` — SHA-256 `408b0b4c6f38a406c681c0c453656a99dd4693be68b78bcfb6adc360d6866a0b`. Preflight/post, journal і statistics summary на місці.
- Зафіксовані шляхи Pi та порядок відновлення — [DAY40 handover](DAY40-HANDOVER.md). При checkpoint не підключалися до Pi, тому поточна наявність файлів у `/var/tmp` має бути перевірена на DAY40.

У GitHub опубліковано лише фінальні документи. Pi, Pixhawk і production code не змінювалися. Вимкнення не виконувалося.
