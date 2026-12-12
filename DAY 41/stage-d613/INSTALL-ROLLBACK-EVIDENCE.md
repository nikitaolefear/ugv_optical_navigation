# D6.13 isolated install and rollback evidence

Live installation was not performed. The checks below ran in a WSL user namespace and chroot. Host `/opt/ugv-disarm/package/auth/web_hmi/app.py` stayed `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`. Host `/run/ugv-disarm-policy` and `/var/lib/ugv-day41-d613` stayed absent.

The chroot used one tmpfs for both production roots and the transaction workspace. `systemctl` inside that chroot was a local stub that returned `inactive`, because the isolated `/run` has no systemd bus. Before isolation, the WSL host reported the three units as `inactive`.

## Commands

```
bash isolated_install.sh install
bash isolated_install.sh after_open_before_token
bash isolated_install.sh mkdir_before_token
```

## Results

- `sha256sum -c --strict SHA256SUMS`: every listed bundle file OK.
- Install then rollback: `INSTALL_ROLLBACK ok`. Candidate hashes were present after install. Seeded baseline hashes were restored after rollback.
- `after_open_before_token`: install stopped, rollback exited non-zero, `recover` exited 0, unproven inode 70 and the foreign file stayed in place, target digests stayed unchanged.
- `mkdir_before_token`: install stopped, rollback exited non-zero, `recover` exited 0, unproven inode 32 and the foreign file stayed in place, target digests stayed unchanged.

`SIGKILL` is not a power-loss test.
