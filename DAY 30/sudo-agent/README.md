# Sudo для агента Cursor (чернетка)

**Не встановлювати без погодження оператора.**  
Не містить паролів. Не дає ARM / RELEASE / тягу / довільний shell.

## Рекомендований порядок

1. **Зараз (без зміни sudoers):** `sudo -v` + глобальний кеш (`timestamp_type=global`, timeout за замовчуванням Debian ≈ 15 хв).
2. **Опційно після погодження:** вузький `NOPASSWD` лише на root-owned файли в `/usr/local/libexec/ugv-day30/`.

Деталі: `../SUDO-AGENT-ACCESS.md`.
