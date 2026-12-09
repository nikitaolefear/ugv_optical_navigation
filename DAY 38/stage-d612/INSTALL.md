# Stage C/D installation — D6.12

Live installation on the rover is blocked. This procedure does not start a mission, open serial, or enable motion output.

## Required base

Accepted Stage B must already be installed. The installer refuses any other bytes for the pinned targets and dependencies.

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- staged `static/app.js` `640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf`
- staged `static/brakes.js` `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99`
- every path in `DEPENDENCIES` inside `bundle.py`
- `recovery/start_hold_only.py` and `recovery/zzzz-day30-4e59f5a.conf` must match the files already installed by Stage B

This package adds `disarm_control/engine.py` and `disarm_control/ledger_policy.py` on both production roots. Both files are the blobs from git `0783e1ff376c2b4dcc3fb4061aeecc60c79cee0c`, paths `hold_only_reconnect/package/disarm_control/engine.py` and `ledger_policy.py`. Digests:

- engine `fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee`
- ledger `4e84131ef9c0bbafcfe99859da6a3b59f28b47d95d9bd93af4bcf2b6b41bb33e`

`static/disarm.js` posts `{request_id}` only. It does not add ARM or force.

## Gates that stay closed

The installer stops before creating its workspace unless the process is root, `/run/ugv-disarm-policy/inhibit` is a regular file, the three units are inactive, `sha256sum -c --strict SHA256SUMS` succeeds, and the live pins match. Do not remove these checks.

The CSP header is unchanged: `default-src 'self'` with no `unsafe-inline` and no `unsafe-eval`.

## Transaction

The workspace is `/var/lib/ugv-day38-d612`, mode `0700`, root-owned, on the same filesystem as both production roots. The intent header is `d612-v1`. The token attribute is `user.ugv_d612`. A second installer that cannot take `flock` stops before it writes a target.

## Command

From the extracted bundle directory, as root, with the inhibit file present and the three units inactive:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py install .
```

Do not start the units. Do not ARM, RELEASE, RESET, SET_MODE, or move. ExternalNav TX stays off.
