# DAY 33 · Відновлення SSH

03.12.2026 UTC. `ssh.service` active, IPv4/IPv6 :22. Обліковий запис `ugvs2` має UID/GID 1000, штатний home і bash. Home та .ssh мають 0700, authorized_keys 0600, власник усіх трьох — ugvs2. Пінований ED25519 host key Pi збігся. Сервер пропонує publickey,password. Журнал поточного boot підтвердив успішний вхід `ugvs2` з ED25519 fingerprint єдиного розпізнаного ключа authorized_keys. Окремий BatchMode-сеанс з `IdentitiesOnly=yes` запропонував локальний `id_ed25519` з іншим fingerprint і отримав відмову. Це пояснює відмову локального клієнта.

Ефективне правило `sshd -T -C` не прочитано. Root-only include і пароль sudo заблокували перевірку. Для окремого читання з консолі Pi оператор може виконати, замінивши адресу клієнта Windows:

```sh
sudo /usr/sbin/sshd -T -C 'user=ugvs2,host=raspberrypi,addr=WINDOWS_CLIENT_IP,laddr=192.168.110.60,lport=22' |
  awk '/^(pubkeyauthentication|authorizedkeysfile|strictmodes|authenticationmethods|passwordauthentication|allowusers|denyusers|allowgroups|denygroups) /'
ssh-keygen -lf ~/.ssh/authorized_keys -E sha256
```

Cursor на Windows має звірити **fingerprint існуючого публічного ключа** з останнім рядком виводу Pi через приватний канал. Підставити шлях до вже наявного ключа, яким користувався Windows:

```powershell
$pub = "$env:USERPROFILE\.ssh\id_ed25519.pub"
ssh-keygen -lf $pub -E sha256
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes -i ($pub -replace '\.pub$','') ugvs2@192.168.110.60 true
```

Якщо fingerprint збігається, вибір цього ключа є мінімальним виправленням. Якщо для .60 бракує довіреного host key, звірити `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256` з консолі Pi та закріпити підтверджений публічний ключ на Windows перед повтором. Якщо fingerprint Windows відрізняється, знайти вже авторизований ключ серед наявних. Заміна або додавання ключа потребує окремого дозволу. Порівняння з Windows ще очікується. Fingerprints і сирі журнали зберігати приватно на Windows.
